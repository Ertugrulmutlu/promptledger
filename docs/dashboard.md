# Dashboard guide

Run `promptledger dashboard` to use the original prompt board plus Evaluations, Release gates, Integrations and Developer tabs. Optional plugins are never automatically downloaded or invoked. Guarded promotion rechecks policy server-side and requires matching dataset hashes; manual labels remain unguarded. Scaffold independent providers with `promptledger plugins scaffold my-provider --out ./plugins/my-provider`; see [Plugin SDK](plugin-sdk.md). The dashboard is local-only, not a multi-user authenticated service.

The workspace's Evaluation Center shows saved runs and explains metric changes. In Release gates, choose a release label and candidate; the visual quality-rule editor offers suite/model pairs with matching nonempty dataset hashes and common metrics from the latest 2,000 saved runs. Use Advanced JSON for custom rules. The backend still rechecks the latest runs before promotion. Integration cards show installed and optional providers, with explicit validation and health checks. If preferences cannot be read, the dashboard displays a diagnostic and disables provider actions without overwriting the preferences. Tests ignore a caller's `PROMPTLEDGER_HOME` unless a test explicitly sets it.

Advanced JSON mode includes an example, a copy action and server-side policy format validation. Use the actual suite/model/metric names from your saved evaluations; format validation is not a gate pass. Introductory evaluation guidance is dismissible; measured trends and errors remain visible. Provider validation and health checks show compact summaries with expandable technical details. If a preference file is invalid, back it up and correct its mapping of provider names to JSON booleans (`true`/`false`); the dashboard never silently resets trust preferences.

### Workspace editing and evaluation

- Open **Prompts → New prompt** to save a first version locally. Open a card and select **Edit latest** to append a new version. Identical content is a no-op; old versions, labels, and evaluation history are not overwritten. Editing preserves author, collection, role, environment and tags, but never copies previous evaluation scores. The editor rejects stale base versions.
- From a prompt detail view, use **Evaluate this version** to open the Evaluation Center with that exact version selected. Install the optional Ollama provider and use a downloaded local model. **Find local models** and **Run evaluation** require explicit confirmation. The test checks a case-sensitive substring of the response and records metrics through the SDK. It is not a semantic evaluator. The provider connects to localhost; avoid cloud-backed models if data must stay local.
- Prompt selection carries across the evaluation and release pages where a matching record exists. Existing release labels and saved comparable results are still required for guarded promotion.
- For a clean demo from the source checkout, run `python demo_workspace.py`. It creates a new temporary directory every time and launches the dashboard against that database only. Simulated scores are marked as such. The temporary directory is retained for inspection; remove it manually after stopping the server if no longer needed.
- No new runtime dependencies. The optional provider packages are still installed separately. HTTP writes are same-origin and session-token protected. Plugins are trusted code, not sandboxed. The dashboard runs one evaluation at a time per server, using the supported built-in provider adapters. You can navigate within the dashboard during inference and receive a completion notification; there is no durable job queue or reload recovery. The dashboard does not launch arbitrary third-party evaluation capabilities or publish remotely.


### Local and cloud model evaluation

Install `promptledger-ollama` for Ollama or `promptledger-openai-compatible` for the supported Chat Completions presets. In **Evaluation Center → Run evaluation**, select a saved version, Local or Cloud, provider and model. The searchable model catalog separates free, paid and unknown pricing where the provider supplies metadata; prices are indicative, not a spending limit. Batch-only models are unavailable for standard evaluation. Batch execution is not supported.

Configure API keys in the environment of the dashboard process, not in prompt text. For example, use `DEEPSEEK_API_KEY` or `OPENROUTER_API_KEY`. The dashboard displays key presence, not proof of validity, and requires explicit approval for remote inference. For model-specific settings and CLI-only custom endpoints, see the [OpenAI-compatible provider guide](../plugins/openai-compatible/README.md).

For a minimal CLI check, run `promptledger init` in a fresh workspace, then `promptledger add --id api-demo --text "Reply only HELLO."` and save the following as `options.json` (choose a model available to your account):

```json
{"id":"api-demo","ref":1,"provider":"deepseek","model":"deepseek-flash","expected":"HELLO","max_tokens":16,"thinking":false,"allow_remote":true}
```

```sh
promptledger plugins run openai-compatible evaluate --options-file options.json --confirm
promptledger eval list --id api-demo
```

This is a case-sensitive substring check, not a semantic benchmark. Reported token usage and cost are saved when available; a token limit is not a cost cap. No automatic retries or cloud fallback. API routing IDs such as `openrouter/free` and `openrouter/auto` are not stable regression baselines; guarded release promotion rejects these results, including older records. Manual labels are not guarded.
