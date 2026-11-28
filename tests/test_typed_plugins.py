import json
from types import SimpleNamespace
from pathlib import Path
import pytest
from promptledger import PromptLedger
from promptledger.sdk import (TypedIntegration, PluginManifest, EvaluationProvider, EvaluationResult, PluginRegistry, PluginContext)
from promptledger.sdk.state import PluginState
from promptledger.integrations import IntegrationSDK
from ledger_ollama import OllamaPlugin
from ledger_promptfoo import PromptfooPlugin
from ledger_mlflow import MLflowPlugin
from ledger_huggingface import HuggingFacePlugin

@pytest.fixture
def ledger(tmp_path):
    obj=PromptLedger(root=tmp_path); obj.init(); obj.add('p','Say hello',role='user'); return obj

@pytest.fixture
def registry(ledger):
    entries=[SimpleNamespace(name=c.manifest.name, load=lambda c=c:c) for c in (OllamaPlugin,PromptfooPlugin,MLflowPlugin,HuggingFacePlugin)]
    return PluginRegistry(entries,state=PluginState(ledger.db_path.parent/'plugins.json'))

def test_state_and_disable(ledger,registry):
    registry.set_enabled('ollama',False)
    assert dict((x['name'],x['status']) for x in registry.list())['ollama']=='disabled'
    with pytest.raises(ValueError,match='disabled'):
        registry.invoke('ollama','healthcheck',ledger,{},True)
    registry.set_enabled('ollama',True)
    assert PluginState(ledger.db_path.parent/'plugins.json').read()=={'ollama':True}
    with pytest.raises(ValueError,match='confirmation'):
        registry.invoke('ollama','healthcheck',ledger,{})

def test_typed_missing_interface():
    class Bad(TypedIntegration):
        manifest=PluginManifest('bad','1',('evaluate',))
    with pytest.raises(ValueError,match='Missing interface'):
        PluginRegistry([SimpleNamespace(name='bad',load=lambda:Bad)]).load('bad')

def test_ollama_evaluation(ledger,registry,monkeypatch):
    calls=[]
    def request(path,payload=None):
        calls.append((path,payload)); return {'response':'hello','total_duration':1230000}
    monkeypatch.setattr('ledger_ollama._request',request)
    result=registry.invoke('ollama','evaluate',ledger,{'id':'p','ref':1,'model':'test','expected':'hello'},True)
    assert result.metrics=={'contains_expected':1,'duration_ms':1.23}
    assert ledger.get_evaluation(result.id)==result
    assert calls==[('/api/generate',{'model':'test','prompt':'Say hello','stream':False})]

def test_ollama_no_overwrite(ledger,registry,tmp_path):
    source=tmp_path/'Modelfile'; source.write_text('FROM test')
    registry.invoke('ollama','import',ledger,{'id':'m','source':str(source)},True)
    with pytest.raises(FileExistsError): registry.invoke('ollama','export',ledger,{'id':'m','ref':1,'destination':str(source)},True)
    registry.invoke('ollama','export',ledger,{'id':'m','ref':1,'destination':str(source),'overwrite':True},True)

def test_secret_not_sent(ledger,registry,monkeypatch):
    with pytest.warns(UserWarning): ledger.add('secret','sk-example')
    monkeypatch.setattr('ledger_ollama._request',lambda *a,**kw:pytest.fail('sent secret'))
    with pytest.raises(ValueError,match='secret'): registry.invoke('ollama','evaluate',ledger,{'id':'secret','ref':1,'model':'test','expected':'hello'},True)

def test_mlflow_roundtrip(ledger,registry,monkeypatch):
    calls=[]
    class Client:
        def load_prompt(self,uri): calls.append(uri); return SimpleNamespace(template='remote prompt')
        def register_prompt(self,**kwargs): calls.append(kwargs); return SimpleNamespace(version=3)
    monkeypatch.setattr('ledger_mlflow._client',lambda opts:Client())
    registry.invoke('mlflow','import',ledger,{'id':'remote','source':'prompts:/name/3'},True)
    assert ledger.get('remote',1).content=='remote prompt'
    result=registry.invoke('mlflow','publish',ledger,{'id':'p','ref':1,'destination':'test'},True)
    assert result.metadata['version']=='3' and calls[-1]['template']=='Say hello'

def test_hf_private_guard_and_artifact(ledger,registry,monkeypatch):
    uploads=[]
    class API:
        private=False
        def repo_info(self,**kw): return SimpleNamespace(private=self.private)
        def upload_file(self,**kw): uploads.append(kw); return SimpleNamespace(commit_url='https://example.test/commit')
    api=API(); monkeypatch.setattr('ledger_huggingface._api',lambda:api)
    opts={'id':'p','ref':1,'destination':'user/dataset'}
    with pytest.raises(ValueError,match='private'): registry.invoke('huggingface','publish',ledger,opts,True)
    assert not uploads
    api.private=True
    result=registry.invoke('huggingface','publish',ledger,opts,True)
    assert json.loads(uploads[0]['path_or_fileobj'])['content']=='Say hello'
    assert result.metadata['path']==uploads[0]['path_in_repo']

def test_legacy_context_is_narrow(ledger):
    from promptledger.sdk import Integration
    class Legacy(Integration):
        manifest=PluginManifest('legacy','1',('healthcheck',))
        def run(self,capability,context,options): return {'no_ledger':context.ledger is None}
    r=PluginRegistry([SimpleNamespace(name='legacy',load=lambda:Legacy)])
    assert r.run('legacy','healthcheck',PluginContext(ledger,True),{})=={'no_ledger':True}

def test_plugin_preferences_invalid_fails_closed(ledger,registry):
    registry.state.path.write_text('{"ollama":"yes"}')
    with pytest.raises(ValueError,match='Invalid plugin'): registry.invoke('ollama','healthcheck',ledger,{},True)
