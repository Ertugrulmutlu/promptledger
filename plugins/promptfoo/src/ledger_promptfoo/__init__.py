"""Import existing Promptfoo JSON summaries without running Node or transmitting data."""
import hashlib
import json
from pathlib import Path
from promptledger.sdk import TypedIntegration, PluginManifest, EvaluationProvider, HealthcheckProvider, EvaluationResult

class PromptfooPlugin(TypedIntegration, EvaluationProvider, HealthcheckProvider):
    manifest = PluginManifest('promptfoo','0.1.0',('evaluate','healthcheck'))
    def healthcheck(self, options):
        return {'status':'ok','mode':'offline-report-import'}

    def evaluate(self, request):
        path = request.options.get('file')
        if not isinstance(path,str) or not path: raise ValueError('Report file required')
        raw = Path(path).read_bytes()
        document = json.loads(raw)
        stats = document.get('results', {}).get('stats')
        if not isinstance(stats,dict): raise ValueError('Expected Promptfoo JSON results.stats')
        passed, failed, errors = stats.get('successes'), stats.get('failures'), stats.get('errors',0)
        if any(type(n) is not int or n<0 for n in (passed,failed,errors)) or passed+failed+errors==0:
            raise ValueError('Invalid or empty Promptfoo statistics')
        return EvaluationResult('promptfoo',{'passed':passed,'failed':failed,'errors':errors,
            'pass_rate':passed/(passed+failed+errors)},request.options.get('model'),
            metadata={'adapter':'promptfoo','report_sha256':hashlib.sha256(raw).hexdigest(),
                      'binding':'user-selected prompt version; report not independently matched'})
