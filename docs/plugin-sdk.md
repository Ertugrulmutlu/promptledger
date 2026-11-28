# PromptLedger Plugin SDK v1

Core is local-first and has no mandatory third-party runtime dependency. Providers are separately installable Python distributions. Discovery uses metadata in the `promptledger.plugins` entry point group, not automatic imports. A plugin must use the same Python environment as Core. Package publication is not required: local editable installs, wheels, private indexes and Git repositories work too. This is SDK API v1, released with Core 0.8; optional providers currently target Core 0.8.x.

## Contract

Subclass `TypedIntegration` and each declared capability interface; implement the matching method. A zero-argument constructor is required. `PluginManifest(name, version, capabilities, api_version=1)` must match the entry point; names are lowercase and collisions are rejected.

| Capability | Interface | Method | Input | Output |
|---|---|---|---|---|
| import | PromptImporter | import_prompt | ImportRequest | ImportedPrompt |
| export | PromptExporter | export_prompt | ExportRequest | OperationResult |
| evaluate | EvaluationProvider | evaluate | EvaluationRequest | EvaluationResult |
| publish | ArtifactPublisher | publish | PublishRequest | OperationResult |
| healthcheck | HealthcheckProvider | healthcheck | options mapping | JSON object |

`RegistryProvider` combines import and publish. `PromptSnapshot` is a frozen dataclass with prompt ID, concrete version, content, SHA-256 and role. Requests carry provider-specific options; validate them. The host resolves refs and owns persistence. It records returned evaluation metrics against the exact selected version, not a mutable alias. The SDK does not pass a database connection or Ledger reference to typed providers. See `src/promptledger/sdk/contracts.py` for field definitions.

Example:

```python
from promptledger.sdk import (
    TypedIntegration, PluginManifest, EvaluationProvider, EvaluationResult,
)

class LengthPlugin(TypedIntegration, EvaluationProvider):
    manifest = PluginManifest('length', '0.1.0', ('evaluate',))

    def evaluate(self, request):
        return EvaluationResult('length', {'characters': len(request.prompt.content)})
```

Package metadata:

```toml
[project.entry-points."promptledger.plugins"]
length = "my_package:LengthPlugin"
```

During development, install Core from this repository first, then `python -m pip install -e ./your-plugin`. The distribution must declare a compatible Core dependency such as `promptledger>=0.8,<0.9`. Use `promptledger plugins validate length --confirm`. To evaluate, put `{"id":"greeting","ref":1}` in a JSON file and run `promptledger plugins run length evaluate --options-file options.json --confirm`.

## Trust and activation

`plugins list` and `plugins doctor` inspect metadata only. `plugins info` and `plugins validate` execute trusted plugin constructors after explicit `--confirm` (even if disabled, for inspection). `plugins run` also requires confirmation; disabled plugins cannot run. `enable` and `disable` save per-workspace preferences next to the SQLite file (`plugins.json`); they do not import code. An unconfigured installed plugin can be used once with explicit confirmation; enabling does not waive confirmation. Legacy local file commands are explicit operations and do not require a separate flag; network commands do. None of these mechanisms is an OS sandbox or a network firewall. Installing an untrusted distribution is itself risky. Providers may have their own network behavior and telemetry; check their settings. The built-in secret heuristic is intentionally limited, not a DLP guarantee. Do not send sensitive prompts without reviewing them. Preferences use atomic replacement but concurrent updates are not serialized.

## Optional providers

- Ollama: local Modelfile I/O, model listing and literal substring evaluation. No extra libraries; loopback HTTP, no proxy/redirect. Export refuses overwrite unless explicitly requested. Ollama itself must be installed separately.
- Promptfoo: offline summary import, no Node runtime required for importing. Manually confirm the report belongs to the prompt version; statistics do not prove that association. Multi-prompt/provider reports are not split automatically.
- MLflow: `mlflow-skinny` client, text registry import and publish. Requires a compatible configured registry (e.g. an already running server). No server or scientific stack installed by Core. Set `MLFLOW_REGISTRY_URI` or `MLFLOW_TRACKING_URI`; no implicit default server. Client interface checked at runtime. Local SQLite and loopback HTTP smoke tests passed; remote authentication/TLS combinations are not comprehensively verified.
- Hugging Face: `huggingface_hub`, existing private dataset only, explicit publish, version-specific artifact digest. Requires credentials configured separately. Repository visibility can change independently of this tool.

- OpenAI-compatible: optional text evaluation and model discovery via fixed presets or CLI custom endpoints. Environment-only credentials, explicit remote approval, no retry/fallback, reported token usage and cost. Dynamic router results cannot be used for regression gates.

No background sync, automatic publishing, globally enforced release gates or package marketplace. Evaluation results work with the existing manual compare/gate commands. These integrations describe interoperability; they do not imply upstream endorsement or partnership.

## Developer tools and dashboard

Create a separate provider without modifying Core:

```sh
promptledger plugins scaffold my-provider --out ./plugins/my-provider
python -m pip install -e ./plugins/my-provider
promptledger plugins conformance my-provider --confirm
python -m unittest discover -s ./plugins/my-provider/tests
```

Scaffold refuses an existing output directory. Conformance validates the loaded manifest and typed interface structure, not runtime correctness or safety. Generated tests exercise the example implementation. The dashboard Developer tab generates these commands; it never installs a package. Integrations lists installed entry points without loading them, changes workspace activation preferences, and only loads code or runs health checks after user confirmation. Health checks may contact configured services. Core has no mandatory dependencies.

Evaluation Center supports explicit local/cloud substring checks via the built-in adapters, as well as saved results. It displays the latest 2,000 runs, with prompt, suite, model, dataset and metric filters. The chart uses the newest matching metric run per version and does not plot unknown dataset identities as comparable trends. Release Manager can preview a gate and atomically promote an existing label using concrete versions, explicit suite/model and matching nonempty dataset hashes. A matching hash is a recorded identity, not proof of data provenance. The policy is entered for the operation; no globally enforced policy is installed. Manual `label set` remains unguarded. Use guarded promotion for release automation that requires this check.

Dashboard is loopback-only (127.0.0.1 or localhost), validates Host and Origin, uses per-server session tokens for writes, and serves a restrictive content security policy. This is browser-request hardening, not authentication against other local processes or isolation from installed plugins. Do not expose it through a proxy or port forward. Concurrent CLI writes to plugin preferences are not serialized across processes.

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
