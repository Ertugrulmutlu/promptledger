"""Regression coverage for release audit findings. All credentials are synthetic."""
import json
import socket
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlencode

import pytest

from promptledger.core import PromptLedger, contains_secret
from promptledger.dashboard.server import create_handler


@pytest.mark.parametrize('prefix', ['hf_', 'gsk_', 'ghp_', 'gho_', 'ghu_', 'ghs_', 'ghr_', 'github_pat_', 'xoxb-', 'AIza'])
def test_extra_credential_families(prefix):
    assert contains_secret('credential=' + prefix + 'Example' * 3)


@pytest.mark.parametrize('text', ['hf_model', 'gsk_test', 'github_pat_', 'Use GitHub and Groq.', 'The model is qwen3.5:4b.'])
def test_normal_prompt_not_flagged(text):
    assert not contains_secret(text)


@pytest.fixture
def ledger(tmp_path):
    p = PromptLedger(db_path=tmp_path / 'ledger.db')
    p.init()
    p.add('p', 'first')
    p.add('p', 'second')
    p.set_label('p', 1, 'prod')
    return p


@pytest.mark.parametrize('suite,model,metadata', [
    ('openai-compatible:openrouter', 'openrouter/free', None),
    ('openai-compatible:openrouter', 'openrouter/auto', {'provider': 'openrouter'}),
    ('test', 'router', {'dynamic_routing': True}),
])
def test_historical_dynamic_gate_blocked(ledger, suite, model, metadata):
    for version in (1, 2):
        ledger.record_evaluation('p', version, suite, {'score': version}, model=model,
                                 dataset_hash='a'*64, metadata=metadata if version == 2 else None)
    policy = {'suite': suite, 'model': model, 'metrics': {'score': {'direction': 'higher', 'max_regression': 0}}}
    assert ledger.compare_evaluations('p', 1, 2, suite, model).candidate_run.version == 2
    with pytest.raises(ValueError, match='Dynamic model routing'):
        ledger.evaluate_gate('p', 1, 2, policy)
    with pytest.raises(ValueError, match='Dynamic model routing'):
        ledger.promote_label('p', 'prod', 1, 2, policy)
    assert ledger.get_label('p', 'prod') == 1
    assert len(ledger.list_evaluations(prompt_id='p')) == 2


@pytest.fixture
def server(ledger):
    srv = ThreadingHTTPServer(('127.0.0.1', 0), create_handler(ledger))
    thread = Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        yield srv.server_port
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=2)


def request(port, method, path, body=None, headers=None):
    conn = HTTPConnection('127.0.0.1', port, timeout=4)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


def test_rejected_http_body_and_non_ascii_token(server, ledger):
    _, session = request(server, 'GET', '/api/session')
    auth = {'X-PromptLedger-Token': session['token']}
    body = json.dumps({'id': 'p', 'content': 'not permitted' + 'x'*60000}).encode()
    for headers in ({}, {'X-PromptLedger-Token': '\xe9'}, {**auth, 'Host': 'example.com'}, {**auth, 'Origin': 'https://example.com'}):
        for _ in range(3):
            status, result = request(server, 'POST', '/api/prompts/save', body,
                                     {'Content-Type': 'application/json', **headers})
            assert status == 403 and 'error' in result
    assert ledger.get('p', 2).content == 'second'
    assert ledger.get('p', 3) is None
    assert request(server, 'GET', '/api/session')[0] == 200


def test_incomplete_rejected_body_cannot_hold_connection(server):
    with socket.create_connection(('127.0.0.1', server), timeout=3) as sock:
        sock.sendall((f'POST /api/prompts/save HTTP/1.1\r\nHost: 127.0.0.1:{server}\r\nContent-Length: 1000\r\n\r\n{{').encode())
        with sock.makefile('rb') as response:
            assert b'403' in response.readline()
    assert request(server, 'GET', '/api/session')[0] == 200


def test_historical_router_http_gate(server, ledger):
    model, suite = 'openrouter/free', 'openai-compatible:openrouter'
    for version in (1, 2):
        ledger.record_evaluation('p', version, suite, {'score': 1}, model=model, dataset_hash='a'*64)
    policy = {'suite': suite, 'model': model, 'metrics': {'score': {'direction': 'higher', 'max_regression': 0}}}
    query = urlencode({'from': 1, 'to': 2, 'policy': json.dumps(policy)})
    status, result = request(server, 'GET', '/api/prompts/p/evaluation-gate?' + query)
    assert status == 400 and 'Dynamic model routing' in result['error']
    _, session = request(server, 'GET', '/api/session')
    status, result = request(server, 'POST', '/api/releases/promote',
        json.dumps({'id': 'p', 'label': 'prod', 'baseline': 1, 'candidate': 2, 'policy': policy}),
        {'X-PromptLedger-Token': session['token'], 'Content-Type': 'application/json'})
    assert status == 400 and 'Dynamic model routing' in result['error']
    assert ledger.get_label('p', 'prod') == 1
