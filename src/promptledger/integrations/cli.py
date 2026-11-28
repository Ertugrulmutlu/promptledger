import json
from dataclasses import asdict, is_dataclass
from . import IntegrationSDK

def configure(subparsers):
    p = subparsers.add_parser('integrations', help='Optional interoperability adapters')
    sub = p.add_subparsers(dest='operation', required=True)
    for name in ('ollama-import','ollama-export','ollama-test','promptfoo-import','mlflow-import','mlflow-publish','hf-publish','artifact'):
        cmd = sub.add_parser(name)
        cmd.add_argument('--id', required=True)
        if name not in ('ollama-import','mlflow-import'):
            cmd.add_argument('--ref', required=True)
        if name in ('ollama-import','ollama-export','promptfoo-import'):
            cmd.add_argument('--file', required=True)
        if name in ('ollama-test','promptfoo-import'):
            cmd.add_argument('--model', required=name=='ollama-test')
        if name=='ollama-export': cmd.add_argument('--overwrite', action='store_true')
        if name=='ollama-test': cmd.add_argument('--expected', required=True)
        if name=='mlflow-import': cmd.add_argument('--uri', required=True)
        if name=='mlflow-publish': cmd.add_argument('--name', required=True)
        if name=='hf-publish': cmd.add_argument('--repo', required=True)
        if name in ('ollama-test','mlflow-import','mlflow-publish','hf-publish'):
            cmd.add_argument('--confirm', action='store_true')

def execute(ledger, a):
    sdk = IntegrationSDK(ledger)
    op = a.operation
    if op=='ollama-import': result=sdk.ollama_import(a.id,a.file)
    elif op=='ollama-export': result=sdk.ollama_export(a.id,a.ref,a.file,a.overwrite)
    elif op=='ollama-test': result=sdk.ollama_test(a.id,a.ref,a.model,a.expected,a.confirm)
    elif op=='promptfoo-import': result=sdk.promptfoo_import(a.id,a.ref,a.file,a.model)
    elif op=='mlflow-import': result=sdk.mlflow_import(a.id,a.uri,a.confirm)
    elif op=='mlflow-publish': result=sdk.mlflow_publish(a.id,a.ref,a.name,a.confirm)
    elif op=='hf-publish': result=sdk.hf_publish(a.id,a.ref,a.repo,a.confirm)
    else: result=sdk.artifact(a.id,a.ref)
    if hasattr(result,'to_dict'): result=result.to_dict()
    elif is_dataclass(result): result=asdict(result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
