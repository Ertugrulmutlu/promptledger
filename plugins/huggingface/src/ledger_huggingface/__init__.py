"""Publish immutable version-specific artifacts to existing private datasets."""
import hashlib
import json
from dataclasses import asdict
from promptledger.sdk import TypedIntegration, PluginManifest, ArtifactPublisher, HealthcheckProvider, OperationResult

def _api():
    try:
        from huggingface_hub import HfApi
    except ImportError as exc:
        raise ValueError('Install huggingface_hub in the plugin environment') from exc
    return HfApi()

class HuggingFacePlugin(TypedIntegration, ArtifactPublisher, HealthcheckProvider):
    manifest = PluginManifest('huggingface','0.1.1',('publish','healthcheck'))
    def healthcheck(self, options):
        _api()
        return {'status':'configured','note':'Client available; credentials and server not tested'}
    def publish(self, request):
        api = _api()
        info = api.repo_info(repo_id=request.destination,repo_type='dataset')
        if info.private is not True: raise ValueError('Only existing private dataset repositories are supported')
        p = request.prompt
        data = json.dumps({'schema_version':1,**asdict(p)},ensure_ascii=False,sort_keys=True,indent=2).encode()
        digest = hashlib.sha256(data).hexdigest()
        path = f'prompts/{digest}.json'
        result = api.upload_file(path_or_fileobj=data,path_in_repo=path,repo_id=request.destination,
            repo_type='dataset',commit_message=f'PromptLedger version {p.version}')
        return OperationResult(request.destination,{'path':path,'artifact_sha256':digest,'commit_url':str(result.commit_url)})
