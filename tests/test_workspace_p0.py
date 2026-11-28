import json
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import pytest
from promptledger.core import PromptLedger
from promptledger.dashboard.server import create_handler
from promptledger.dashboard.api import compare_versions
from promptledger.sdk.developer import scaffold, conformance
from promptledger.sdk import PluginRegistry, PluginManifest, TypedIntegration, HealthcheckProvider

POLICY = {'suite':'test','model':'m','metrics':{'score':{'direction':'higher','max_regression':0}}}

@pytest.fixture
def ledger(tmp_path):
    p=PromptLedger(db_path=tmp_path/'ledger.db');p.init()
    for i,score in enumerate([1,0,2],1):
        p.add('p',str(i));p.record_evaluation('p',i,'test',{'score':score},model='m',dataset_hash='a'*64)
    p.set_label('p',1,'prod');return p

def test_guarded_promotion(ledger):
    assert not ledger.promote_label('p','prod',1,2,POLICY)['promoted']
    assert ledger.get_label('p','prod')==1
    assert ledger.promote_label('p','prod',1,3,POLICY)['promoted']
    assert ledger.get_label('p','prod')==3
    with pytest.raises(ValueError,match='changed'): ledger.promote_label('p','prod',1,2,POLICY)

def test_dataset_guard(ledger):
    ledger.record_evaluation('p',3,'test',{'score':3},model='m',dataset_hash='b'*64)
    assert not ledger.promote_label('p','prod',1,3,POLICY)['promoted']
    assert ledger.get_label('p','prod')==1

def test_compare_finds_older_compatible_suite(ledger):
    ledger.record_evaluation('p',1,'other',{'score':0},model='z')
    assert compare_versions(ledger,'p',1,2)['evaluation']['suite']=='test'

def test_scaffold(tmp_path):
    root=scaffold('my-test',tmp_path/'provider')
    assert 'promptledger.plugins' in (root/'pyproject.toml').read_text()
    compile((root/'src/ledger_my_test/__init__.py').read_text(),'generated','exec')
    with pytest.raises(FileExistsError): scaffold('my-test',root)
    with pytest.raises(ValueError): scaffold('../bad',tmp_path/'bad')
    assert not (tmp_path/'bad').exists()

def test_conformance():
    class Plugin(TypedIntegration,HealthcheckProvider):
        manifest=PluginManifest('demo','1',('healthcheck',))
        def healthcheck(self,options): raise AssertionError('must not execute healthcheck')
    class Entry:
        name='demo'
        def load(self): return Plugin
    registry=PluginRegistry(entries=[Entry()])
    with pytest.raises(ValueError): conformance(registry,'demo')
    assert conformance(registry,'demo',True)['passed']

def test_workspace_http(ledger):
    server=ThreadingHTTPServer(('127.0.0.1',0),create_handler(ledger));Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    def req(path,data=None,headers=None):
        h=dict(headers or {}); body=None
        if data is not None: h['Content-Type']='application/json';body=json.dumps(data).encode()
        with urlopen(Request(base+path,data=body,headers=h),timeout=4) as r: return json.load(r)
    try:
        token=req('/api/session')['token']; auth={'X-PromptLedger-Token':token}
        payload={'id':'p','label':'prod','baseline':1,'candidate':2,'policy':POLICY}
        for h in [{},{**auth,'Origin':'https://example.com'},{**auth,'Host':'example.com'}]:
            with pytest.raises(HTTPError) as err: req('/api/releases/promote',payload,h)
            assert err.value.code==403
        with pytest.raises(HTTPError) as err: req('/api/releases/promote',payload,auth)
        assert err.value.code==409 and not json.load(err.value)['promoted']
        payload['candidate']=3
        assert req('/api/releases/promote',payload,auth)['promoted']
        assert req('/api/releases')['labels'][0]['version']==3
        assert 'plugins' in req('/api/plugins')
        with urlopen(base+'/') as r:
            assert 'frame-ancestors' in r.headers['Content-Security-Policy']
            assert b'Evaluation Center' in r.read()
    finally: server.shutdown();server.server_close()

def test_plugin_http_actions(ledger, monkeypatch):
    from promptledger.sdk.state import PluginState
    class Plugin(TypedIntegration,HealthcheckProvider):
        manifest=PluginManifest('demo','1',('healthcheck',))
        def healthcheck(self,options): return {'status':'ok'}
    calls=[]
    class Entry:
        name='demo'
        def load(self): calls.append('load');return Plugin
    registry=PluginRegistry(entries=[Entry()],state=PluginState(ledger.db_path.parent/'plugins.json'))
    monkeypatch.setattr('promptledger.dashboard.server.registry_for',lambda ledger:registry)
    server=ThreadingHTTPServer(('127.0.0.1',0),create_handler(ledger));Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    def get(path):
        with urlopen(base+path,timeout=4) as r:return json.load(r)
    token=get('/api/session')['token']
    def post(path,data):
        with urlopen(Request(base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','X-PromptLedger-Token':token}),timeout=4) as r:return json.load(r)
    try:
        assert get('/api/plugins')['plugins'][0]['status']=='available';assert not calls
        post('/api/plugins/state',{'name':'demo','enabled':False});assert not calls
        with pytest.raises(HTTPError):post('/api/plugins/healthcheck',{'name':'demo','confirmed':True})
        with pytest.raises(HTTPError):post('/api/plugins/validate',{'name':'demo'})
        assert not calls
        post('/api/plugins/state',{'name':'demo','enabled':True});assert not calls
        assert post('/api/plugins/validate',{'name':'demo','confirmed':True})['name']=='demo'
        assert post('/api/plugins/healthcheck',{'name':'demo','confirmed':True})['status']=='ok'
    finally:server.shutdown();server.server_close()


def test_workspace_preferences_bom_and_invalid_state(ledger):
    from promptledger.sdk.state import PluginState
    path=ledger.db_path.parent/'plugins.json'
    path.write_text('{"ollama": false}',encoding='utf-8-sig')
    assert PluginState(path).read()=={'ollama':False}
    path.write_text('{invalid',encoding='utf-8')
    server=ThreadingHTTPServer(('127.0.0.1',0),create_handler(ledger));Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    try:
        with urlopen(base+'/api/plugins',timeout=4) as r: result=json.load(r)
        assert 'preferences' in result['state_error']
        assert all(p['status'] in {'unknown','conflict'} for p in result['plugins'])
        with urlopen(base+'/api/session',timeout=4) as r: token=json.load(r)['token']
        req=Request(base+'/api/plugins/state',data=b'{"name":"ollama","enabled":true}',headers={'Content-Type':'application/json','X-PromptLedger-Token':token})
        with pytest.raises(HTTPError) as err: urlopen(req,timeout=4)
        assert err.value.code==400
        assert path.read_text()=='{invalid'
    finally:server.shutdown();server.server_close()


def test_policy_validation_is_authenticated_and_read_only(ledger):
    server=ThreadingHTTPServer(('127.0.0.1',0),create_handler(ledger));Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    try:
        with urlopen(base+'/api/session',timeout=4) as r: token=json.load(r)['token']
        def validate(policy, authenticated=True):
            headers={'Content-Type':'application/json'}
            if authenticated: headers['X-PromptLedger-Token']=token
            req=Request(base+'/api/releases/validate-policy',data=json.dumps({'policy':policy}).encode(),headers=headers)
            with urlopen(req,timeout=4) as r: return json.load(r)
        with pytest.raises(HTTPError) as err: validate(POLICY,False)
        assert err.value.code==403
        assert validate(POLICY)=={'valid':True}
        for invalid in [{}, {'metrics':{'score':{'direction':'wrong','max_regression':0}}}, {'metrics':{'score':{'direction':'higher','max_regression':-1}}}]:
            with pytest.raises(HTTPError) as err: validate(invalid)
            assert err.value.code==400
        assert ledger.get_label('p','prod')==1
    finally:server.shutdown();server.server_close()
