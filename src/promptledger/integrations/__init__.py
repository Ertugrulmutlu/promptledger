"""Compatibility facade for optional, independently installed providers."""
from dataclasses import asdict
from ..sdk.cli import registry_for
from ..sdk import PromptSnapshot

class IntegrationSDK:
    def __init__(self, ledger):
        self.ledger = ledger

    def record(self, prompt_id, ref):
        record = self.ledger.get(prompt_id,self.ledger.resolve_ref(prompt_id,ref).resolved_version)
        if record is None: raise ValueError('Prompt version not found')
        return record

    def _invoke(self, provider, capability, confirmed=True, **options):
        return registry_for(self.ledger).invoke(provider,capability,self.ledger,options,confirmed)

    def ollama_import(self,prompt_id,path):
        return self._invoke('ollama','import',id=prompt_id,source=str(path))
    def ollama_export(self,prompt_id,ref,path,overwrite=False):
        return self._invoke('ollama','export',id=prompt_id,ref=ref,destination=str(path),overwrite=overwrite)
    def ollama_test(self,prompt_id,ref,model,expected,confirmed=False):
        return self._invoke('ollama','evaluate',confirmed,id=prompt_id,ref=ref,model=model,expected=expected)
    def promptfoo_import(self,prompt_id,ref,path,model=None):
        return self._invoke('promptfoo','evaluate',id=prompt_id,ref=ref,file=str(path),model=model)
    def mlflow_import(self,prompt_id,uri,confirmed=False):
        return self._invoke('mlflow','import',confirmed,id=prompt_id,source=uri)
    def mlflow_publish(self,prompt_id,ref,name,confirmed=False):
        return self._invoke('mlflow','publish',confirmed,id=prompt_id,ref=ref,destination=name)
    def artifact(self,prompt_id,ref):
        r=self.record(prompt_id,ref)
        return {'schema_version':1,**asdict(PromptSnapshot(r.prompt_id,r.version,r.content,r.content_hash,r.role))}
    def hf_publish(self,prompt_id,ref,repo_id,confirmed=False):
        return self._invoke('huggingface','publish',confirmed,id=prompt_id,ref=ref,destination=repo_id)
