"""Local Ollama provider; uses only the Python standard library."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from promptledger.sdk import (TypedIntegration, PluginManifest, PromptImporter, PromptExporter,
    EvaluationProvider, HealthcheckProvider, ImportedPrompt, EvaluationResult, OperationResult)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def _request(path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request('http://127.0.0.1:11434'+path, data=body, headers={'Content-Type':'application/json'})
    # Never use environment proxies or follow a redirect with prompt content.
    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=120) as response:
        return json.load(response)

class OllamaPlugin(TypedIntegration, PromptImporter, PromptExporter, EvaluationProvider, HealthcheckProvider):
    manifest = PluginManifest('ollama', '0.1.0', ('import','export','evaluate','healthcheck'))

    def healthcheck(self, options):
        return {'status':'ok','models':[m['name'] for m in _request('/api/tags').get('models',[])]}

    def import_prompt(self, request):
        return ImportedPrompt(Path(request.source).read_text(encoding='utf-8'), 'modelfile', 'Ollama Modelfile import')

    def export_prompt(self, request):
        if request.prompt.role != 'modelfile': raise ValueError('Export requires a Modelfile record')
        path = Path(request.destination)
        with path.open('w' if request.options.get('overwrite') is True else 'x', encoding='utf-8', newline='') as f:
            f.write(request.prompt.content)
        return OperationResult(str(path))

    def evaluate(self, request):
        if request.prompt.role == 'modelfile': raise ValueError('Test a prompt, not a Modelfile')
        model, expected = request.options.get('model'), request.options.get('expected')
        if not isinstance(model,str) or not model.strip() or not isinstance(expected,str) or not expected:
            raise ValueError('Nonempty model and expected required')
        result = _request('/api/generate', {'model':model,'prompt':request.prompt.content,'stream':False})
        if not isinstance(result.get('response'), str): raise ValueError('Invalid Ollama response')
        metrics = {'contains_expected':int(expected in result['response'])}
        if type(result.get('total_duration')) is int and result['total_duration'] >= 0:
            metrics['duration_ms'] = result['total_duration']/1e6
        return EvaluationResult('ollama', metrics, model, hashlib.sha256(expected.encode()).hexdigest(), {'adapter':'ollama'})
