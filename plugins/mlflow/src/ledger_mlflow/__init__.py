"""Optional MLflow client bridge. No MLflow server is bundled."""
import os
from promptledger.sdk import TypedIntegration, PluginManifest, RegistryProvider, HealthcheckProvider, ImportedPrompt, OperationResult

def _client(options):
    uri = options.get('registry_uri') or os.environ.get('MLFLOW_REGISTRY_URI') or os.environ.get('MLFLOW_TRACKING_URI')
    if not isinstance(uri,str) or not uri.strip():
        raise ValueError('Set MLFLOW_REGISTRY_URI or MLFLOW_TRACKING_URI, or supply registry_uri')
    try:
        from mlflow import MlflowClient
    except ImportError as exc:
        raise ValueError('Install mlflow-skinny in the plugin environment') from exc
    client = MlflowClient(registry_uri=uri)
    if not callable(getattr(client,'load_prompt',None)) or not callable(getattr(client,'register_prompt',None)):
        raise ValueError('Installed MLflow client does not expose the Prompt Registry API')
    return client

class MLflowPlugin(TypedIntegration, RegistryProvider, HealthcheckProvider):
    manifest = PluginManifest('mlflow','0.1.0',('import','publish','healthcheck'))
    def healthcheck(self, options):
        _client(options)
        return {'status':'configured','note':'Client API available; server connectivity not tested'}
    def import_prompt(self, request):
        prompt = _client(request.options).load_prompt(request.source)
        if prompt is None or not isinstance(prompt.template,str): raise ValueError('Only text templates are supported')
        return ImportedPrompt(prompt.template,'template','MLflow import: '+request.source)
    def publish(self, request):
        p = request.prompt
        result = _client(request.options).register_prompt(name=request.destination,template=p.content,
            commit_message=f'PromptLedger {p.prompt_id}@{p.version} sha256={p.content_hash}')
        return OperationResult(request.destination,{'version':str(result.version),'content_hash':p.content_hash})
