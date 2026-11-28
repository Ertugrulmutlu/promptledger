import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace

import pytest
from promptledger import PromptLedger
from promptledger.sdk import PluginRegistry, EvaluationRequest, PromptSnapshot
from ledger_openai_compatible import OpenAICompatiblePlugin
import ledger_openai_compatible as adapter


@pytest.fixture
def live(monkeypatch):
    monkeypatch.delenv('PROMPTLEDGER_API_KEY', raising=False)
    calls = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self):
            calls.append((self.path, None, self.headers.get('Authorization')))
            if self.path.endswith('/redirect/models'):
                self.send_response(302); self.send_header('Location', '/v1/models'); self.end_headers(); return
            self.send_response(200); self.end_headers(); self.wfile.write(b'{"data":[{"id":"test"}]}')
        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            calls.append((self.path, data, self.headers.get('Authorization')))
            self.send_response(200); self.end_headers()
            self.wfile.write(json.dumps({'choices':[{'finish_reason':'stop','message':{'content':'HELLO'}}], 'usage':{'prompt_tokens':5,'completion_tokens':1,'total_tokens':6}}).encode())
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True); thread.start()
    try: yield f'http://127.0.0.1:{server.server_port}/v1', calls
    finally: server.shutdown(); server.server_close(); thread.join()


def opts(**kw):
    return {'provider':'openrouter','allow_remote':True,'model':'test','expected':'HELLO',**kw}


def request(options, content='Say hello', role='user'):
    return EvaluationRequest(PromptSnapshot('p',1,content,'hash',role),options)


def test_real_http_registry_roundtrip(live,tmp_path):
    url,calls = live
    ledger = PromptLedger(root=tmp_path); ledger.init(); ledger.add('p','Say hello')
    plugin = OpenAICompatiblePlugin
    registry = PluginRegistry([SimpleNamespace(name=plugin.manifest.name, load=lambda:plugin)])
    cfg = {'provider':'custom','base_url':url}
    assert registry.invoke('openai-compatible','healthcheck',ledger,cfg,True)['models']==['test']
    params = dict(cfg,id='p',ref=1,model='test',expected='HELLO')
    result=registry.invoke('openai-compatible','evaluate',ledger,params,True)
    assert result.metrics['contains_expected']==1 and result.metrics['total_tokens']==6
    assert ledger.get_evaluation(result.id)==result
    assert calls[-1]==('/v1/chat/completions',{'model':'test','messages':[{'role':'user','content':'Say hello'}],'stream':False,'max_tokens':1024},None)
    other=registry.invoke('openai-compatible','evaluate',ledger,dict(params,expected='NO'),True)
    assert other.metrics['contains_expected']==0 and other.dataset_hash!=result.dataset_hash
    assert url not in json.dumps(result.metadata)


def test_redirect_blocked(live):
    url,calls=live
    with pytest.raises(ValueError,match='HTTP 302'):
        OpenAICompatiblePlugin().healthcheck({'provider':'custom','base_url':url+'/redirect'})
    assert len(calls)==1


@pytest.mark.parametrize('bad',[
    {'allow_remote':False}, {'allow_remote':'true'}, {'api_key':'secret'}, {'base_url':'https://example.com'},
    {'provider':'custom','base_url':'http://example.com/v1'}, {'provider':'custom','base_url':'https://user:pass@example.com/v1'},
    {'provider':'custom','base_url':'https://example.com/v1?key=x'}, {'provider':'custom','base_url':'https://example.com/v1#x'},
    {'provider':'custom','base_url':'https://example.com/../v1'}, {'max_tokens':0}, {'max_tokens':True}, {'expected':''},
])
def test_invalid_options_no_request(monkeypatch,bad):
    monkeypatch.setenv('OPENROUTER_API_KEY','fake-key')
    monkeypatch.setenv('PROMPTLEDGER_API_KEY','fake-custom-key')
    monkeypatch.setattr(adapter,'_request',lambda *a,**k: pytest.fail('unexpected request'))
    with pytest.raises(ValueError): OpenAICompatiblePlugin().evaluate(request(opts(**bad)))


def test_missing_key_and_secret(monkeypatch):
    monkeypatch.delenv('OPENROUTER_API_KEY',raising=False)
    monkeypatch.setattr(adapter,'_request',lambda *a,**k: pytest.fail('unexpected request'))
    with pytest.raises(ValueError,match='OPENROUTER_API_KEY'): OpenAICompatiblePlugin().evaluate(request(opts()))
    with pytest.raises(ValueError,match='secret'): OpenAICompatiblePlugin().evaluate(request(opts(),content='sk-example'))


@pytest.mark.parametrize('preset,field', [('openrouter','max_completion_tokens'),('openai','max_completion_tokens'),('deepseek','max_tokens'),('groq','max_completion_tokens')])
def test_remote_payload_and_usage(monkeypatch,preset,field):
    base,env,_=adapter.PRESETS[preset]; monkeypatch.setenv(env,'test-secret-key')
    def respond(b,k,path,payload):
        assert (b,k,path)==(base,'test-secret-key','/chat/completions')
        assert payload[field]==1024 and 'expected' not in payload
        return {'choices':[{'finish_reason':'stop','message':{'content':'HELLO'}}], 'usage':{'cost':0.001,'total_tokens':10}}
    monkeypatch.setattr(adapter,'_request',respond)
    r=OpenAICompatiblePlugin().evaluate(request(opts(provider=preset)))
    assert r.metrics['contains_expected']==1 and r.metrics['total_tokens']==10
    assert ('cost_usd' in r.metrics)==(preset=='openrouter')
    assert 'test-secret-key' not in str(r)


@pytest.mark.parametrize('response',[{}, {'choices':[]}, {'choices':[{'finish_reason':'length','message':{'content':'HELLO'}}]}, {'choices':[{'finish_reason':'stop','message':{'content':None}}]}])
def test_invalid_completion(monkeypatch,response):
    monkeypatch.setenv('OPENROUTER_API_KEY','test-key')
    monkeypatch.setattr(adapter,'_request',lambda *a,**k:response)
    with pytest.raises(ValueError): OpenAICompatiblePlugin().evaluate(request(opts()))


@pytest.mark.parametrize('preset,field,value', [
    ('deepseek', 'thinking', {'type':'disabled'}),
    ('openrouter', 'reasoning', {'enabled':False}),
])
def test_thinking_opt_out(monkeypatch,preset,field,value):
    monkeypatch.setenv(adapter.PRESETS[preset][1], 'test-key')
    calls=[]
    def respond(b,k,path,payload):
        calls.append(payload)
        return {'choices':[{'finish_reason':'stop','message':{'content':'HELLO'}}]}
    monkeypatch.setattr(adapter,'_request',respond)
    plugin=OpenAICompatiblePlugin()
    a=plugin.evaluate(request(opts(provider=preset,max_tokens=16,thinking=False)))
    b=plugin.evaluate(request(opts(provider=preset,max_tokens=16)))
    assert calls[0][field]==value and field not in calls[1]
    assert a.dataset_hash!=b.dataset_hash and a.metadata['thinking'] is False

@pytest.mark.parametrize('preset,thinking',[('deepseek','false'),('openai',False),('openrouter',None)])
def test_invalid_thinking(monkeypatch,preset,thinking):
    monkeypatch.setenv(adapter.PRESETS[preset][1], 'test-key')
    monkeypatch.setattr(adapter,'_request',lambda *a,**k: pytest.fail('unexpected request'))
    with pytest.raises(ValueError,match='thinking'):
        OpenAICompatiblePlugin().evaluate(request(opts(provider=preset,thinking=thinking)))

@pytest.mark.parametrize('model',['openrouter/free','openrouter/auto'])
def test_dynamic_router_not_comparable(monkeypatch,model):
    monkeypatch.setenv('OPENROUTER_API_KEY','test-key')
    monkeypatch.setattr(adapter,'_request',lambda *a,**k:{'model':'vendor/model','choices':[{'finish_reason':'stop','message':{'content':'HELLO'}}]})
    result=OpenAICompatiblePlugin().evaluate(request(opts(model=model)))
    assert result.dataset_hash is None and result.metadata['dynamic_routing'] is True
    assert result.metadata['actual_model']=='vendor/model'


def test_catalog_prices_and_batch(monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY','fake-key')
    monkeypatch.setattr(adapter,'_request',lambda *a,**k:{'data':[
        {'id':'a:free','pricing':{'prompt':'0','completion':'0','request':'0'}},
        {'id':'paid','name':'Paid model','pricing':{'prompt':'0.000001','completion':'0.000002'},'endpoints':['/api/v1/chat/completions','/api/v1/batches']},
        {'id':'batch','name':'Model (batch)','pricing':{'prompt':'0.0000005','completion':'0.000001'},'endpoints':['/api/v1/batches']},
        {'id':'unknown','pricing':{'prompt':'NaN','completion':False}},
        {'id':'request-fee','pricing':{'prompt':'0','completion':'0','request':'0.01'}},
        {'id':'embed','endpoints':['/api/v1/embeddings']},
    ]})
    result=OpenAICompatiblePlugin().healthcheck({'provider':'openrouter','allow_remote':True})
    rows={m['id']:m for m in result['catalog']}
    assert rows['a:free']['pricing']=='free'
    assert rows['paid']['pricing']=='paid' and rows['paid']['input_per_million']==1 and rows['paid']['output_per_million']==2
    assert rows['paid']['batch']=='supported' and rows['paid']['selectable']
    assert rows['batch']['batch']=='only' and not rows['batch']['selectable']
    assert rows['unknown']['pricing']=='unknown' and 'input_per_million' not in rows['unknown']
    assert rows['request-fee']['pricing']=='paid' and rows['request-fee']['per_request']==0.01
    assert not rows['embed']['selectable']
    monkeypatch.setenv('DEEPSEEK_API_KEY','fake-key')
    assert all(m['pricing']=='unknown' for m in OpenAICompatiblePlugin().healthcheck({'provider':'deepseek','allow_remote':True})['catalog'])
