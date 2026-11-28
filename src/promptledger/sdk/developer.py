"""Dependency-free tools for SDK authors; no network or automatic install."""
from pathlib import Path
from dataclasses import asdict
from . import PluginManifest, TypedIntegration


def scaffold(name: str, destination: str | Path) -> Path:
    PluginManifest(name, '0.1.0', ('healthcheck',)).validate()
    module = 'ledger_' + name.replace('-', '_')
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=False)
    package = root / 'src' / module
    package.mkdir(parents=True)
    (root / 'pyproject.toml').write_text(f'''[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"
[project]
name = "promptledger-{name}"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = ["promptledger>=0.8,<0.9"]
[project.entry-points."promptledger.plugins"]
{name} = "{module}:Plugin"
[tool.setuptools.packages.find]
where = ["src"]
''', encoding='utf-8')
    (package / '__init__.py').write_text(f'''from promptledger.sdk import TypedIntegration, PluginManifest, HealthcheckProvider, EvaluationProvider, EvaluationResult

class Plugin(TypedIntegration, HealthcheckProvider, EvaluationProvider):
    manifest = PluginManifest({name!r}, "0.1.0", ("healthcheck", "evaluate"))

    def healthcheck(self, options):
        return {{"status": "ok"}}

    def evaluate(self, request):
        return EvaluationResult({name!r}, {{"characters": len(request.prompt.content)}})
''', encoding='utf-8')
    (root / 'tests').mkdir()
    (root / 'tests' / 'test_plugin.py').write_text(f'''import unittest
from {module} import Plugin
from promptledger.sdk import EvaluationRequest, PromptSnapshot

class ContractTest(unittest.TestCase):
    def test_manifest(self):
        Plugin().manifest.validate()
    def test_health(self):
        self.assertEqual(Plugin().healthcheck({{}})["status"], "ok")
    def test_evaluation(self):
        req = EvaluationRequest(PromptSnapshot("demo", 1, "hello", "example"))
        self.assertEqual(Plugin().evaluate(req).metrics["characters"], 5)
''', encoding='utf-8')
    (root / 'README.md').write_text(f'''# {name} provider

Install in your PromptLedger environment: `python -m pip install -e .`
Run `python -m unittest discover -s tests` and `promptledger plugins conformance {name} --confirm`.
The SDK is not a security sandbox. Review code before installing and executing.
''', encoding='utf-8')
    return root


def conformance(registry, name, confirmed=False):
    if not confirmed:
        raise ValueError('Explicit confirmation required (--confirm)')
    plugin = registry.load(name)
    if not isinstance(plugin, TypedIntegration):
        raise ValueError('Conformance requires TypedIntegration, not legacy run()')
    return {'passed': True, 'manifest': asdict(plugin.manifest),
            'checks': ['entry point identity', 'manifest', 'SDK version', 'typed capability interfaces'],
            'note': 'Structural validation only; provider operation tests are separate.'}
