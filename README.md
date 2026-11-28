<p align="center">
  <img src="https://raw.githubusercontent.com/Ertugrulmutlu/promptledger/main/assests/PromptLedger.png" alt="PromptLedger" width="144">
</p>

<h1 align="center">PromptLedger</h1>

<p align="center">
  <a href="https://ertugrulmutlu.github.io/promptledger/"><strong>Official Website</strong></a> |
  <a href="https://ertugrulmutlu.github.io/promptledger/reference/"><strong>API Reference</strong></a>
</p>
<h3 align="center">Version prompts. Evaluate changes. Control releases.</h3>
<p align="center">
  An open-source, local-first workspace for the prompt engineering lifecycle.<br>
  From the first prompt to the next release — with history, evaluation evidence and an extensible plugin ecosystem.
</p>
<p align="center">
  <a href="https://pypi.org/project/promptledger/"><img alt="PyPI version" src="https://img.shields.io/pypi/v/promptledger?label=PyPI"></a>
  <a href="https://github.com/Ertugrulmutlu/promptledger/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Ertugrulmutlu/promptledger/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://pypi.org/project/promptledger/"><img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white"></a>
  <a href="https://github.com/Ertugrulmutlu/promptledger/blob/main/LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-2ea44f"></a>
  <img alt="Local-first" src="https://img.shields.io/badge/architecture-local--first-555">
  <a href="https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/plugin-sdk.md"><img alt="Plugin SDK v1" src="https://img.shields.io/badge/Plugin_SDK-v1-8250df"></a>
</p>
<p align="center">
  <a href="#quickstart"><strong>Quickstart</strong></a> ·
  <a href="#developer-workspace">Dashboard</a> ·
  <a href="#plugin-ecosystem">Integrations</a> ·
  <a href="#build-your-own-plugin">Plugin SDK</a> ·
  <a href="https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/README.md">Documentation</a> ·
  <a href="https://github.com/Ertugrulmutlu/promptledger/releases/tag/v0.8.0">Release v0.8.0</a>
</p>

---

## Your prompts deserve an engineering workflow.

A prompt change can alter accuracy, latency, cost and downstream behavior. Yet prompts often live in scattered files, notebooks and chat histories, with no clear record of what changed or why a version was released.

**PromptLedger treats prompts as versioned engineering artifacts rather than disposable text.** Save every meaningful revision, inspect its changes, attach evaluation results, compare candidates against a baseline and make release decisions with evidence. Work through a CLI, Python API or built-in browser dashboard — and connect the tools you already use through optional plugins.

> **New in v0.8.0 — The Plugin Ecosystem Update.** A typed public SDK, five independently packaged integrations, editable prompt workspace, Evaluation Center, guarded release promotion and developer tools. [Explore the release →](https://github.com/Ertugrulmutlu/promptledger/releases/tag/v0.8.0)

| Version & review | Evaluate & compare | Gate & release | Extend & integrate |
| :--- | :--- | :--- | :--- |
| Append-only history, content hashes, diffs, metadata and rule-based reviews | Store benchmark metrics, compare compatible runs, invoke optional model checks | Release labels, audit history, regression policies and guarded dashboard promotion | Typed SDK, provider discovery, scaffolding and separately installable plugins |

**No hosted backend. No required cloud account. Zero mandatory third-party runtime dependencies in Core.** Install integrations only when you need them.

## Quickstart

Requires Python 3.10 or later. Core includes the CLI, Python API and local dashboard.

```bash
python -m pip install promptledger
promptledger --version
```

In a fresh workspace, create a prompt, save a new revision and review the change:

```bash
promptledger init
promptledger add --id onboarding --text "Write a concise onboarding email." --reason "Initial version"
promptledger add --id onboarding --text "Write a concise onboarding email with three next steps." --reason "Add actionable steps"
promptledger label set --id onboarding --version 1 --name prod
promptledger label set --id onboarding --version 2 --name staging
promptledger review --id onboarding --from prod --to staging
```

Open your workspace in the browser:

```bash
promptledger dashboard
```

That is all you need to get started. No database server, API key or external model is required for Core prompt operations.

## Developer workspace

The built-in dashboard brings prompt development, evaluation and release decisions into one local interface. It ships with Core; no separate frontend installation is required.

| Workspace | What you can do |
| :--- | :--- |
| **Prompts** | Create and edit versions, search, inspect metadata, timelines, labels, markers and side-by-side diffs. |
| **Evaluation Center** | Inspect saved runs, filter metrics, compare versions and explicitly run supported local or cloud substring checks. |
| **Release Manager** | Build regression policies, preview a gate and promote an existing release label with a server-side policy recheck. |
| **Integrations** | Discover installed providers, manage per-workspace activation, validate trusted plugins and run confirmed health checks. |
| **Developer Center** | Generate scaffolding and conformance commands for your own independent provider. |

Prompt edits append new versions rather than rewriting history. Old evaluation scores are not copied to new prompt versions. The dashboard is local-only, not a hosted or authenticated multi-user service.

[Dashboard guide →](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/dashboard.md)

## Plugin ecosystem

**Bring your own models, evaluation tools and registries.** PromptLedger Core remains lightweight; integrations are separate Python distributions using SDK API v1. Install only the providers your workflow requires.

| Integration | What it does | Distribution |
| :--- | :--- | :--- |
| [Ollama](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/ollama/README.md) | Import/export Modelfiles, discover local models and run literal substring evaluations. | [![PyPI](https://img.shields.io/pypi/v/promptledger-ollama?label=ollama)](https://pypi.org/project/promptledger-ollama/) |
| [Promptfoo](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/promptfoo/README.md) | Import offline evaluation reports and attach metrics to prompt versions. | [![PyPI](https://img.shields.io/pypi/v/promptledger-promptfoo?label=promptfoo)](https://pypi.org/project/promptledger-promptfoo/) |
| [MLflow](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/mlflow/README.md) | Import and publish text prompts through a configured MLflow Prompt Registry. | [![PyPI](https://img.shields.io/pypi/v/promptledger-mlflow?label=mlflow)](https://pypi.org/project/promptledger-mlflow/) |
| [Hugging Face](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/huggingface/README.md) | Publish version-specific prompt artifacts to an existing private dataset. | [![PyPI](https://img.shields.io/pypi/v/promptledger-huggingface?label=huggingface)](https://pypi.org/project/promptledger-huggingface/) |
| [OpenAI-compatible](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/openai-compatible/README.md) | Discover models and run text Chat Completions checks through supported local and remote endpoints. | [Release wheel](https://github.com/Ertugrulmutlu/promptledger/releases/download/v0.8.0/promptledger_openai_compatible-0.1.0-py3-none-any.whl) |

The OpenAI-compatible adapter includes presets for **OpenAI, DeepSeek, OpenRouter, Groq, LM Studio and vLLM**. Custom endpoints are CLI-only. Compatibility with every model or deployment is not guaranteed. Remote inference requires explicit approval and may incur costs.

### Install and manage providers

```bash
python -m pip install promptledger-ollama
python -m pip install promptledger-promptfoo
python -m pip install promptledger-mlflow
python -m pip install promptledger-huggingface
```

The OpenAI-compatible plugin is available now as a GitHub Release wheel; its PyPI publication is pending.

```bash
python -m pip install https://github.com/Ertugrulmutlu/promptledger/releases/download/v0.8.0/promptledger_openai_compatible-0.1.0-py3-none-any.whl
```

```bash
promptledger plugins list
promptledger plugins doctor
promptledger plugins validate ollama --confirm
promptledger plugins conformance ollama --confirm
promptledger plugins enable ollama
```

Discovery and doctor inspect entry-point metadata without loading plugin code. Validation and conformance load trusted code after explicit confirmation; conformance checks structure, not runtime safety. Plugins are not sandboxed. An installed plugin may be used with explicit confirmation; activation preferences do not remove confirmation requirements.

[Integration guide →](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/integrations.md)

## From prompt change to release decision

| 01 · Version | 02 · Review | 03 · Evaluate | 04 · Gate |
| :--- | :--- | :--- | :--- |
| Save an immutable prompt revision | Inspect the changes | Compare compatible metrics against a baseline | Apply a regression policy |

**Pass** → Guarded dashboard promotion &nbsp;·&nbsp; **Fail** → Revise the candidate and evaluate again.

PromptLedger attaches evaluation metrics to concrete prompt versions. Compare compatible runs by suite, model and dataset identity; define what a regression means for your workflow instead of relying on a single universal quality score.

<details>
<summary><strong>Example: compare a candidate and apply a regression gate</strong></summary>

Using the `onboarding` prompt from the Quickstart, create these two example files. The metrics are simulated, not measured benchmark results.

**baseline.json**

```json
{"suite":"support-v1","model":"test-model","dataset_hash":"demo-support-v1","metrics":{"accuracy":0.84,"latency_ms":380}}
```

**candidate.json**

```json
{"suite":"support-v1","model":"test-model","dataset_hash":"demo-support-v1","metrics":{"accuracy":0.87,"latency_ms":410}}
```

```bash
promptledger eval record --id onboarding --ref prod --file baseline.json
promptledger eval record --id onboarding --ref staging --file candidate.json
promptledger eval compare --id onboarding --from prod --to staging --suite support-v1 --model test-model
```

Save the regression policy as **gate.json**:

```json
{
  "suite": "support-v1",
  "model": "test-model",
  "metrics": {
    "accuracy": {"direction": "higher", "max_regression": 0.02},
    "latency_ms": {"direction": "lower", "max_regression_percent": 15}
  }
}
```

```bash
promptledger eval gate --id onboarding --from prod --to staging --policy gate.json
```

Exit codes: `0` pass, `3` regression, `2` invalid input or missing compatible data, `1` unexpected operational failure. Replace simulated metrics and dataset identities with actual benchmark evidence in real workflows.

</details>

Guarded dashboard promotion rechecks policy against concrete versions and matching nonempty dataset identities. A matching recorded identity is not proof of data provenance. Manual label changes are unguarded; no global release policy is silently enforced. Dynamic routing results are excluded from regression gates. Built-in substring checks are smoke tests, not semantic quality benchmarks.

[Full evaluation and release guide →](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/user-guide.md)

## Python API

Use PromptLedger from applications, scripts or research notebooks without starting the dashboard.

```python
from promptledger import PromptLedger

ledger = PromptLedger()
ledger.init()
ledger.add("summary", "Summarize in three bullets.")
ledger.add("summary", "Summarize in five concise bullets.")
ledger.record_evaluation(
    prompt_id="summary", ref=1, suite="demo", model="test-model",
    metrics={"accuracy": 0.84},
)
ledger.record_evaluation(
    prompt_id="summary", ref=2, suite="demo", model="test-model",
    metrics={"accuracy": 0.87},
)
print(ledger.compare_evaluations("summary", 1, 2, suite="demo", model="test-model").metrics)
```

These metrics are illustrative. For real evaluations, use consistent model and dataset identities and actual measured results.

## Build your own plugin

PromptLedger is designed to be extended **without modifying Core**. Create a provider for your internal evaluation framework, a custom model endpoint or your own registry. SDK v1 defines typed contracts for import, export, evaluation, publication and health checks.

```bash
promptledger plugins scaffold my-provider --out ./my-provider
python -m pip install -e ./my-provider
promptledger plugins conformance my-provider --confirm
```

A minimal evaluation provider:

```python
from promptledger.sdk import (
    TypedIntegration, PluginManifest, EvaluationProvider, EvaluationResult,
)

class LengthPlugin(TypedIntegration, EvaluationProvider):
    manifest = PluginManifest("length", "0.1.0", ("evaluate",))

    def evaluate(self, request):
        return EvaluationResult("length", {"characters": len(request.prompt.content)})
```

Register it in the provider's `pyproject.toml`:

```toml
[project.entry-points."promptledger.plugins"]
length = "my_package:LengthPlugin"
```

The host resolves prompt references, supplies concrete snapshots and owns persistence of evaluation results. Providers can be installed from local projects, wheels, private indexes or Git repositories; publishing to PyPI is optional.

[SDK reference →](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/plugin-sdk.md) · [Community plugin example →](https://github.com/Ertugrulmutlu/promptledger/tree/main/examples/community-plugin)

## Architecture

```text
CLI  ·  Python API  ·  Local browser dashboard
                       │
               PromptLedger Core
                ┌──────┴──────┐
          SQLite workspace   Typed Plugin SDK v1
                              ├─ Ollama
                              ├─ Promptfoo
                              ├─ MLflow
                              ├─ Hugging Face
                              ├─ OpenAI-compatible
                              └─ Your own provider
```

| Design decision | Why it matters |
| :--- | :--- |
| Local-first storage | Prompt history, labels and evaluation records live in a local SQLite workspace. |
| Zero mandatory Core runtime dependencies | Start with a small Python package and add optional integrations independently. |
| Versioned evaluation evidence | Review metrics alongside concrete prompt versions rather than losing the context of a change. |
| Explicit provider execution | Decide when supported provider operations run; no automatic cloud fallback or background sync. |
| Open extension contracts | Implement independent providers using a documented SDK without forking Core. |

Default storage is `.promptledger/promptledger.db` at the Git root, or current directory outside Git. Override it using `PROMPTLEDGER_HOME` or the Python `db_path` option.

## Security, privacy and limitations

Core does not require network access or telemetry. Optional providers may contact external services and transmit prompt data when explicitly invoked. Review endpoints, credentials, cost and retention policies before executing a remote operation; local endpoints can also forward requests remotely.

The dashboard binds to loopback and uses Host/Origin checks, per-server write tokens and a restrictive Content Security Policy. These are browser-request hardening measures, not isolation from other local processes or installed plugins. Do not expose the dashboard through proxies or port forwarding.

Keep credentials out of prompts and options files. Secret detection is heuristic, not a data-loss prevention guarantee. PromptLedger is not a hosted multi-user prompt platform, LLM or agent framework. It does not provide automatic provider downloads, background synchronization, batch inference or a durable evaluation job queue.

### Third-Party Plugin Disclaimer

PromptLedger provides an extensible SDK that enables independent developers to create and distribute their own plugins.

Third-party plugins are not necessarily developed, reviewed, audited, maintained, certified, or endorsed by the PromptLedger maintainers.

Users are responsible for evaluating the security, reliability, licensing, and privacy practices of third-party plugins before installing or executing them.

Third-party plugins are not sandboxed and operate with the permissions of the host Python process. They may access local files, environment variables, credentials, and network resources.

Installation and use of independently developed plugins are at the user's own risk.

To the extent permitted by applicable law, the PromptLedger maintainers disclaim liability for damages, data loss, security incidents, privacy violations, unauthorized network activity, and financial costs arising from the installation or use of third-party plugins.

The availability of the PromptLedger SDK does not imply endorsement, certification, or a guarantee of compatibility for third-party plugins.

Provider names describe interoperability, not endorsement or partnership. See the [security policy](https://github.com/Ertugrulmutlu/promptledger/blob/main/SECURITY.md) for reporting vulnerabilities.

## Release quality

The v0.8.0 release passed **211 Windows regression tests**, GitHub Actions CI, strict Twine checks for all 12 distribution artifacts and clean installation of Core and all five optional providers from local wheels. Four providers and Core were additionally installed from PyPI, with SHA-256 integrity verified for all 10 published files at the time of release. These checks do not constitute a security certification or guarantee compatibility with all external services.

[Release notes](https://github.com/Ertugrulmutlu/promptledger/releases/tag/v0.8.0) · [CI workflow](https://github.com/Ertugrulmutlu/promptledger/actions/workflows/ci.yml) · [Changelog](https://github.com/Ertugrulmutlu/promptledger/blob/main/CHANGELOG.md)

## Documentation & community

| Resource | Start here for |
| :--- | :--- |
| [Documentation index](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/README.md) | All guides and reference material |
| [User guide](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/user-guide.md) | CLI, versioning, evaluation and release workflows |
| [Dashboard guide](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/dashboard.md) | The local developer workspace |
| [Integration guide](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/integrations.md) | Provider setup, commands and lifecycle |
| [Plugin SDK](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/plugin-sdk.md) | Building and distributing independent plugins |
| [Contributing](https://github.com/Ertugrulmutlu/promptledger/blob/main/CONTRIBUTING.md) | Development workflow and contributions |
| [Issues](https://github.com/Ertugrulmutlu/promptledger/issues) | Bug reports and feature requests |

### Development

```bash
git clone https://github.com/Ertugrulmutlu/promptledger.git
cd promptledger
python -m pip install -e ".[test]"
python -m pytest
```

For provider development install the relevant package from `./plugins/<name>` in the same environment. For a fresh isolated demo from a full source checkout, run `python demo_workspace.py` (simulated evaluation data). The legacy Streamlit viewer remains optional via `promptledger[ui]` and `promptledger ui`; the browser dashboard is the primary interface.

## License

Open source under the [MIT License](https://github.com/Ertugrulmutlu/promptledger/blob/main/LICENSE). Contributions, reproducible bug reports and independent provider implementations are welcome.

---
<p align="center"><strong>Build better prompts. Keep the evidence. Own the workflow.</strong></p>
<p align="center"><a href="https://github.com/Ertugrulmutlu/promptledger">GitHub</a> · <a href="https://pypi.org/project/promptledger/">PyPI</a> · <a href="https://github.com/Ertugrulmutlu/promptledger/releases">Releases</a></p>
