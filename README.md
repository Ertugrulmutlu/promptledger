<p align="center">
  <img src="https://raw.githubusercontent.com/Ertugrulmutlu/promptledger/main/assests/PromptLedger.png" alt="PromptLedger" width="420">
</p>

<h1 align="center">PromptLedger</h1>
<p align="center"><strong>Version prompts. Evaluate changes. Control releases.</strong></p>
<p align="center">Local-first prompt lifecycle management for developers and AI researchers.</p>
<p align="center">
  <a href="https://github.com/Ertugrulmutlu/promptledger/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Ertugrulmutlu/promptledger/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://pypi.org/project/promptledger/"><img alt="PyPI" src="https://img.shields.io/pypi/v/promptledger"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-blue">
  <img alt="MIT" src="https://img.shields.io/badge/License-MIT-green">
  <img alt="Local-first" src="https://img.shields.io/badge/architecture-local--first-555">
</p>
<p align="center">
  <a href="https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/README.md">Documentation</a> ·
  <a href="https://github.com/Ertugrulmutlu/promptledger/blob/main/CHANGELOG.md">Changelog</a> ·
  <a href="https://github.com/Ertugrulmutlu/promptledger/issues">Issues</a>
</p>

PromptLedger treats prompts as versioned engineering artifacts rather than disposable text. Keep immutable prompt history, review changes, record evaluations, and make evidence-based release decisions in a local SQLite workspace. Use the CLI, Python API or built-in browser dashboard; extend the workflow with optional typed plugins when needed.

Core has **zero mandatory third-party runtime dependencies** and requires no hosted backend, account or telemetry. Optional plugins may contact selected services explicitly. PromptLedger is not an LLM or agent framework, hosted prompt platform, or multi-user service.

## What you can do

| Capability | Description |
|---|---|
| Version control | Append-only history, content hashes, diff modes, metadata, search and deterministic exports |
| Review | Rule-based summaries and Markdown review artifacts without model calls |
| Release management | Moving labels, label audit history, stable/milestone markers, evaluation gates and guarded dashboard promotion |
| Evaluation | Record external benchmark metrics, compare compatible runs, or invoke optional model checks |
| Developer workspace | Local prompt editor, timeline, side-by-side comparisons, evaluation history, release and integration management |
| Extensibility | Typed SDK v1, entry-point discovery, provider scaffolding and structural conformance checks |

## How it works

```text
Save prompt -> Review diff -> Record / run evaluation -> Compare -> Gate
    |                                                           |
    +-------------- local SQLite history <--- release label ----+

CLI / Python API / local dashboard
                  |
             Core + SDK v1
                  |
    Optional, explicitly invoked providers
```

Manual label changes are unguarded. The dashboard's guarded promotion rechecks policy against concrete versions and matching nonempty dataset identities. No global release policy is silently enforced.

## Installation

```sh
python -m pip install promptledger
promptledger --version
```

These installation instructions target the published release. To try the 0.8.0 source checkout before its PyPI publication:

```sh
git clone https://github.com/Ertugrulmutlu/promptledger.git
cd promptledger
python -m pip install -e .
```

Python 3.10 or later is required; the CI configuration is intended for Python 3.10–3.12 on Windows, macOS and Linux. The CLI, Python API and local dashboard are included in Core.

## Quickstart

In a fresh workspace, save two versions, assign release labels and review their differences. These commands work in Bash and PowerShell:

```sh
promptledger init
promptledger add --id onboarding --text "Write a concise onboarding email." --reason "Initial version"
promptledger add --id onboarding --text "Write a concise onboarding email with three next steps." --reason "Add actionable steps"
promptledger label set --id onboarding --version 1 --name prod
promptledger label set --id onboarding --version 2 --name staging
promptledger review --id onboarding --from prod --to staging
```

Create `baseline.json` and `candidate.json` with the following **illustrative, simulated** evaluation results (replace the dataset identifier and metrics with actual benchmark evidence in production):

**baseline.json**

```json
{"suite":"support-v1","model":"test-model","dataset_hash":"demo-support-v1","metrics":{"accuracy":0.84,"latency_ms":380}}
```

**candidate.json**

```json
{"suite":"support-v1","model":"test-model","dataset_hash":"demo-support-v1","metrics":{"accuracy":0.87,"latency_ms":410}}
```

```sh
promptledger eval record --id onboarding --ref prod --file baseline.json
promptledger eval record --id onboarding --ref staging --file candidate.json
promptledger eval compare --id onboarding --from prod --to staging --suite support-v1 --model test-model
```

Save a policy as `gate.json`:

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

```sh
promptledger eval gate --id onboarding --from prod --to staging --policy gate.json
promptledger dashboard
```

Gate exit codes: `0` pass, `3` regression, `2` invalid input or missing compatible data, `1` unexpected operational failure. Recorded dataset identities are not independent proof of provenance. See the [user guide](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/user-guide.md) for detailed gate semantics and shell-specific examples.

## Local developer workspace

```sh
promptledger dashboard
```

- **Prompts:** create and edit versions, search, inspect timeline, markers and diffs.
- **Evaluation Center:** compare saved runs, discover models and explicitly run supported local/cloud substring checks.
- **Release Manager:** preview regression policies and guard release-label promotion.
- **Integrations:** inspect and configure installed providers, validate and run confirmed health checks.
- **Developer Center:** generate commands to scaffold and validate a standalone plugin.

The dashboard is served on loopback by a small local HTTP server. Layout preferences are browser-local; prompt history and evaluation results stay in SQLite. [Explore the dashboard guide](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/dashboard.md).

## Optional integrations

Install only the providers you need. Each targets Core 0.8.x and is separately distributed at version 0.1.0.

| Provider | What it supports | Package |
|---|---|---|
| [Ollama](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/ollama/README.md) | Modelfile I/O, local model discovery, substring checks | `promptledger-ollama` |
| [Promptfoo](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/promptfoo/README.md) | Offline evaluation report import | `promptledger-promptfoo` |
| [MLflow](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/mlflow/README.md) | Text prompt registry import and publication | `promptledger-mlflow` |
| [Hugging Face](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/huggingface/README.md) | Versioned artifact publication to an existing private dataset | `promptledger-huggingface` |
| [OpenAI-compatible](https://github.com/Ertugrulmutlu/promptledger/blob/main/plugins/openai-compatible/README.md) | Text Chat Completions checks and model discovery | `promptledger-openai-compatible` |

Example after package publication:

```sh
python -m pip install promptledger-ollama
promptledger plugins list
promptledger plugins conformance ollama --confirm
```

A running Ollama server and a downloaded model are needed for live Ollama evaluation. For source installations use `python -m pip install -e ./plugins/ollama` instead (install Core first). OpenAI-compatible presets include OpenAI, OpenRouter, DeepSeek, Groq, LM Studio and vLLM; custom endpoints are CLI-only. Compatibility with every model or remote deployment is not guaranteed. Remote calls require explicit consent and may incur costs. Substring checks are smoke tests, not semantic benchmarks.

[Integration guide](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/integrations.md) · [Plugin SDK](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/plugin-sdk.md)

## Python API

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

## Build your own plugin

```sh
promptledger plugins scaffold my-provider --out ./my-provider
python -m pip install -e ./my-provider
promptledger plugins conformance my-provider --confirm
```

SDK v1 defines typed import, export, evaluation, publication and healthcheck contracts. Discovery uses Python entry-point metadata; the host owns prompt/evaluation persistence. Providers do not need to be published on PyPI. [Read the SDK guide](https://github.com/Ertugrulmutlu/promptledger/blob/main/docs/plugin-sdk.md).

## Storage, privacy and limitations

- Default storage: `.promptledger/promptledger.db` at the Git root (or current directory outside Git). Override with `PROMPTLEDGER_HOME` or Python `db_path`.
- Core does not require network access. Explicitly invoked providers may transmit prompts; even local endpoints may forward requests remotely. Review credentials, endpoint trust and retention policies.
- Plugins are trusted Python code, not sandboxed. Secret checks are heuristic. Keep credentials out of prompts and options files.
- The dashboard is local-only, not an authenticated multi-user server. Do not expose it through proxies or port forwarding. No automatic provider download, cloud fallback, background synchronization or batch inference.

## Development and license

From the complete source checkout:

```sh
python -m pip install -e ".[test]"
python -m pytest
```

Legacy Streamlit UI: install `promptledger[ui]` and run `promptledger ui`; the dashboard is the primary interface.

Contributions and reproducible bug reports are welcome through GitHub. PromptLedger is MIT-licensed. Provider names describe interoperability, not endorsement or partnership.

## Third-Party Plugin Disclaimer

PromptLedger provides an extensible SDK that enables independent
developers to create and distribute their own plugins.

Third-party plugins are not necessarily developed, reviewed, audited,
maintained, certified, or endorsed by the PromptLedger maintainers.

Users are responsible for evaluating the security, reliability,
licensing, and privacy practices of third-party plugins before
installing or executing them.

Third-party plugins are not sandboxed and operate with the permissions
of the host Python process. They may access local files, environment
variables, credentials, and network resources.

Installation and use of independently developed plugins are at the
user's own risk.

To the extent permitted by applicable law, the PromptLedger maintainers
disclaim liability for damages, data loss, security incidents, privacy
violations, unauthorized network activity, and financial costs arising
from the installation or use of third-party plugins.

The availability of the PromptLedger SDK does not imply endorsement,
certification, or a guarantee of compatibility for third-party plugins.
