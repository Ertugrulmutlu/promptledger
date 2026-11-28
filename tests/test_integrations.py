import json
import pytest
from promptledger import PromptLedger
from promptledger.integrations import IntegrationSDK

@pytest.fixture
def sdk(tmp_path, monkeypatch):
    from ledger_ollama import OllamaPlugin
    from ledger_promptfoo import PromptfooPlugin
    from types import SimpleNamespace
    entries = [SimpleNamespace(name=c.manifest.name, load=lambda c=c:c) for c in (OllamaPlugin, PromptfooPlugin)]
    monkeypatch.setattr("promptledger.sdk.registry.metadata.entry_points",lambda **kw: entries)
    ledger=PromptLedger(root=tmp_path)
    ledger.init()
    ledger.add('p','Hello')
    return IntegrationSDK(ledger)

def test_artifact(sdk):
    assert sdk.artifact('p',1)['content']=='Hello'

def test_confirmation(sdk):
    with pytest.raises(ValueError,match='confirmation'):
        sdk.mlflow_publish('p',1,'remote')

def test_modelfile(sdk,tmp_path):
    p=tmp_path/'Modelfile'; p.write_text('FROM llama3\nSYSTEM Hello')
    sdk.ollama_import('m',p)
    out=tmp_path/'out'; sdk.ollama_export('m',1,out)
    assert out.read_text()==p.read_text()

def test_promptfoo(sdk,tmp_path):
    p=tmp_path/'report.json'; p.write_text(json.dumps({'results':{'stats':{'successes':3,'failures':1}}}))
    run=sdk.promptfoo_import('p',1,p)
    assert run.metrics['pass_rate']==.75
