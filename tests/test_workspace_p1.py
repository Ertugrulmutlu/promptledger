import json
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import pytest
from promptledger.core import PromptLedger
from promptledger.dashboard.server import create_handler
from promptledger.sdk import PluginRegistry
from promptledger.sdk.state import PluginState
from ledger_ollama import OllamaPlugin

@pytest.fixture
def workspace(tmp_path, monkeypatch):
    ledger=PromptLedger(db_path=tmp_path/'ledger.db'); ledger.init()
    class Entry:
        name='ollama'
        def load(self): return OllamaPlugin
    registry=PluginRegistry(entries=[Entry()], state=PluginState(tmp_path/'plugins.json'))
    monkeypatch.setattr('promptledger.dashboard.server.registry_for',lambda _:registry)
    calls=[]
    def request(path,payload=None):
        calls.append((path,payload)); return {'response':'HELLO','total_duration':1230000}
    monkeypatch.setattr('ledger_ollama._request',request)
    server=ThreadingHTTPServer(('127.0.0.1',0),create_handler(ledger));Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    with urlopen(base+'/api/session') as r: token=json.load(r)['token']
    def post(path,data,auth=True):
        headers={'Content-Type':'application/json'}
        if auth:headers['X-PromptLedger-Token']=token
        with urlopen(Request(base+path,data=json.dumps(data).encode(),headers=headers),timeout=5) as r: return json.load(r)
    try:yield ledger,post,calls,registry
    finally:server.shutdown();server.server_close()

def test_create_edit_and_stale(workspace):
    ledger,post,_,_=workspace
    data={'id':'p','base_version':0,'content':'hello','reason':'initial','collection':'test','role':'user','tags':'one, two'}
    with pytest.raises(HTTPError) as err:post('/api/prompts/save',data,False)
    assert err.value.code==403
    assert post('/api/prompts/save',data)['version']==1
    ledger.record_evaluation('p',1,'suite',{'score':1})
    with pytest.raises(HTTPError):post('/api/prompts/save',data)
    data.update(base_version=1,content='new text',reason='edit')
    assert post('/api/prompts/save',data)['version']==2
    assert ledger.get('p',1).content=='hello'
    r=ledger.get('p',2);assert r.role=='user' and r.tags==['one','two'] and r.collection=='test'
    assert not ledger.list_evaluations('p',2)
    data['base_version']=2
    assert not post('/api/prompts/save',data)['created']
    assert len(ledger.list('p'))==2

def test_invalid_and_secret(workspace):
    ledger,post,_,_=workspace
    base={'id':'p','base_version':0,'content':'sk-example','reason':'test'}
    with pytest.raises(HTTPError):post('/api/prompts/save',base)
    assert ledger.get('p') is None
    for overrides in [{'id':'../bad'},{'base_version':False},{'content':' '},{'reason':''}]:
        with pytest.raises(HTTPError):post('/api/prompts/save',{**base,'allow_secret':True,**overrides})
    assert ledger.get('p') is None

def test_local_evaluation(workspace):
    ledger,post,calls,registry=workspace
    ledger.add('p','Say hello');ledger.add('p','Say goodbye')
    payload={'id':'p','version':1,'provider':'ollama','model':'local','expected':'HELLO','confirmed':True}
    for overrides in [{'confirmed':False},{'provider':'mlflow'},{'version':True},{'expected':''}]:
        with pytest.raises(HTTPError):post('/api/evaluations/run',{**payload,**overrides})
    assert not calls
    registry.set_enabled('ollama',False)
    with pytest.raises(HTTPError):post('/api/evaluations/run',payload)
    assert not calls
    registry.set_enabled('ollama',True)
    run=post('/api/evaluations/run',payload)
    assert run['version']==1 and run['metrics']['contains_expected']==1
    assert calls[0][1]['prompt']=='Say hello'
    assert ledger.get_evaluation(run['id']).version==1
    ledger.add('secret','sk-example',warn_on_secrets=False)
    with pytest.raises(HTTPError):post('/api/evaluations/run',{**payload,'id':'secret'})
    assert len(calls)==1

def test_optimistic_version(tmp_path):
    ledger=PromptLedger(db_path=tmp_path/'ledger.db');ledger.init();ledger.add('p','old')
    with pytest.raises(ValueError,match='changed'):ledger.add('p','new',expected_base_version=0)
    assert len(ledger.list('p'))==1
    assert ledger.add('p','new',expected_base_version=1)['version']==2


def test_demo_isolated(tmp_path, monkeypatch):
    from demo_workspace import create_demo
    home=tmp_path/'demo'
    monkeypatch.setenv('PROMPTLEDGER_HOME',str(tmp_path/'other'))
    ledger=create_demo(home)
    assert ledger.db_path==home/'promptledger.db'
    assert not (tmp_path/'other').exists()
    assert ledger.get_label('release-demo','prod')==1
    assert all(r.metadata['simulated'] is True for r in ledger.list_evaluations('release-demo'))
    with pytest.raises(FileExistsError):create_demo(home)


def test_running_evaluation_does_not_block_prompt_writes(workspace, monkeypatch):
    from threading import Event
    from concurrent.futures import ThreadPoolExecutor
    ledger, post, _, _ = workspace
    ledger.add('p', 'Original')
    entered, finish = Event(), Event()
    def slow_request(path, payload=None):
        entered.set()
        assert finish.wait(4), 'Test did not release inference'
        return {'response': 'HELLO', 'total_duration': 1000000}
    monkeypatch.setattr('ledger_ollama._request', slow_request)
    payload = {'id':'p','version':1,'provider':'ollama','model':'local','expected':'HELLO','confirmed':True}
    with ThreadPoolExecutor(max_workers=2) as pool:
        future = pool.submit(post, '/api/evaluations/run', payload)
        try:
            assert entered.wait(2)
            with pytest.raises(HTTPError) as err:
                post('/api/evaluations/run', payload)
            assert err.value.code == 409
            saved = pool.submit(post, '/api/prompts/save', {'id':'p','base_version':1,'content':'Edited while running','reason':'new version'}).result(timeout=2)
            assert saved['version'] == 2
            assert not future.done()
        finally:
            finish.set()
        run = future.result(timeout=3)
    assert run['version'] == 1
    assert ledger.get('p', 2).content == 'Edited while running'
    assert not ledger.list_evaluations('p', 2)


def test_api_evaluation_and_catalog(workspace, monkeypatch):
    import ledger_openai_compatible as adapter
    from types import SimpleNamespace
    from promptledger.dashboard.api import model_providers
    ledger, post, _, registry = workspace
    ledger.add('p', 'Reply HELLO')
    registry = PluginRegistry([SimpleNamespace(name='openai-compatible', load=lambda:adapter.OpenAICompatiblePlugin)], state=registry.state)
    monkeypatch.setattr('promptledger.dashboard.server.registry_for',lambda _:registry)
    monkeypatch.setenv('DEEPSEEK_API_KEY','fake-private-key')
    calls=[]
    def respond(base,key,path,payload=None):
        calls.append((base,key,path,payload))
        if path=='/models': return {'data':[{'id':'deepseek-flash'}]}
        return {'model':'deepseek-flash','choices':[{'finish_reason':'stop','message':{'content':'HELLO'}}],'usage':{'total_tokens':13}}
    monkeypatch.setattr(adapter,'_request',respond)
    providers=model_providers(registry)
    assert 'fake-private-key' not in json.dumps(providers)
    assert next(p for p in providers['providers'] if p['id']=='deepseek')['ready']
    data={'provider':'deepseek','id':'p','version':1,'model':'deepseek-flash','expected':'HELLO','confirmed':True,'allow_remote':True,'max_tokens':16,'thinking':False}
    for overrides in [{'allow_remote':False},{'confirmed':False},{'base_url':'https://example.com'},{'api_key':'secret'},{'max_tokens':True},{'thinking':'false'}]:
        with pytest.raises(HTTPError):post('/api/evaluations/run',{**data,**overrides})
    with pytest.raises(HTTPError):post('/api/evaluations/models',{'provider':'deepseek','confirmed':True})
    with pytest.raises(HTTPError):post('/api/evaluations/models',{'provider':'deepseek','confirmed':True,'allow_remote':True},False)
    assert not calls
    assert post('/api/evaluations/models',{'provider':'deepseek','confirmed':True,'allow_remote':True})=={'models':['deepseek-flash'],'catalog':[{'id':'deepseek-flash','name':'deepseek-flash','pricing':'unknown','batch':'unknown','selectable':True}]}
    result=post('/api/evaluations/run',data)
    assert result['metrics']['total_tokens']==13 and result['metrics']['contains_expected']==1
    assert result['metadata']['actual_model']=='deepseek-flash'
    assert calls[-1][-1]=={'model':'deepseek-flash','messages':[{'role':'user','content':'Reply HELLO'}],'stream':False,'max_tokens':16,'thinking':{'type':'disabled'}}
    assert 'fake-private-key' not in json.dumps(result)
    registry.set_enabled('openai-compatible',False)
    with pytest.raises(HTTPError):post('/api/evaluations/run',data)
    assert len(calls)==2
