# User guide

[Documentation index](README.md) · [Quickstart](../README.md) · [Dashboard](dashboard.md) · [Providers](integrations.md)

The commands below are reference examples; initialize a workspace and create the referenced versions and labels before running them.

## Command reference

These examples are independent reference commands, not additional steps in the Quickstart:

```bash
promptledger list --id onboarding
promptledger show --id onboarding --version 2
promptledger status --id onboarding

promptledger diff --id onboarding --from prod --to staging
promptledger diff --id onboarding --from 1 --to 2 --mode context
promptledger diff --id onboarding --from 1 --to 2 --mode ndiff
promptledger diff --id onboarding --from 1 --to 2 --mode metadata
promptledger diff --id onboarding --from 1 --to 2 --mode summary
promptledger review --id onboarding --from prod --to staging

promptledger search --contains "friendly" --id onboarding
promptledger search --collection support-bot --role system

promptledger marker set --id onboarding --version 2 --name stable
promptledger marker list --id onboarding
promptledger stable --id onboarding
promptledger milestone --id onboarding --version 1

promptledger export --format jsonl --out prompt_history.jsonl
promptledger export --format csv --out prompt_history.csv
promptledger export review --id onboarding --from prod --to staging --format md --out review.md
```

`promptledger add --quick` reuses `author`, `tags`, `env`, `collection`, and `role` from the latest version of the same prompt unless explicitly overridden. It does not inherit `reason` or legacy prompt-version `metrics`. Unchanged content remains a no-op. `promptledger search` returns exit code `0` and prints `0 results` when nothing matches.

## Dashboard

For the full workspace walkthrough, see [Dashboard guide](dashboard.md).

The dashboard is a local prompt workspace for reviewing PromptLedger history and evaluation results. It starts a small local web server and serves static HTML/CSS/JavaScript against the existing SQLite database.

```bash
promptledger dashboard
promptledger dashboard --port 8765
```

The first screen shows prompt cards in a draggable workspace board. Click a card to open prompt text, metadata, version history, evaluation runs, labels, markers, and side-by-side prompt and metric comparisons. Card layout is saved only in browser `localStorage`.

Create prompts and append new versions with the editor; historical versions are immutable. Use Evaluation Center for saved metrics or explicit local/cloud checks, Release Manager for guarded label promotion, Integrations to manage optional providers, and Developer Center to scaffold plugins. The dashboard is loopback-only and is not a multi-user authenticated service. Its session-token and same-origin protections are not an OS sandbox.

## Evaluation runs and regression gates

Core stores external benchmark results and results returned by explicitly invoked optional evaluation providers. Core-only installs make no model calls. Every evaluation run is attached to a concrete prompt version even when it is recorded through a label. Repeated runs of the same suite are retained.

### Bash: inline JSON

```bash
promptledger eval record \
  --id onboarding \
  --ref prod \
  --suite support-v1 \
  --model test-model \
  --metrics '{"accuracy":0.84,"latency_ms":380}'
```

### PowerShell: JSON file

For PowerShell, `--file` is recommended because native executable argument parsing may alter quotes in inline JSON.

```powershell
$evaluation = [ordered]@{
  suite = "support-v1"
  model = "test-model"
  metrics = [ordered]@{
    accuracy = 0.84
    latency_ms = 380
  }
  metadata = [ordered]@{
    seed = 42
    sample_count = 100
  }
} | ConvertTo-Json -Depth 5

[System.IO.File]::WriteAllText(
  (Join-Path $PWD "evaluation-result.json"),
  $evaluation,
  [System.Text.UTF8Encoding]::new($false)
)

promptledger eval record `
  --id onboarding `
  --ref prod `
  --file .\evaluation-result.json
```

### Evaluation commands

```bash
promptledger eval record --id onboarding --ref staging --file evaluation-result.json
promptledger eval list --id onboarding --ref staging --suite support-v1 --model test-model
promptledger eval show --run 12
promptledger eval compare --id onboarding --from prod --to staging --suite support-v1 --model test-model
promptledger eval export --id onboarding --format jsonl --out evaluations.jsonl
```

The file payload may contain `suite`, `model`, `dataset_hash`, `metrics`, and `metadata`. `--metrics` and `--file` are mutually exclusive; when `--file` is used, explicit `--suite`, `--model`, or `--dataset-hash` values override the corresponding file fields, while `--metadata` is rejected to avoid an ambiguous merge.

Evaluation lists and exports are ordered newest first by creation timestamp, using run ID as a stable tiebreaker. Comparison selects the newest baseline run matching the requested suite/model, then selects the newest candidate run with that exact suite and model. If no filters are supplied, the newest baseline determines the compatibility pair. Incompatible runs are never combined. Percentage delta is unavailable when the baseline is zero.

A gate policy is a JSON object:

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
promptledger eval gate --id onboarding --from prod --to staging --policy promptledger-gate.json
```

Gate exit code `0` means pass, `3` means a valid gate detected a regression, and `2` means invalid input, a malformed policy, or missing compatible evaluation data. Missing policy metrics fail the gate. A percentage threshold cannot permit a positive regression from a zero baseline; use an absolute threshold for that case.

Policy directions are `higher` and `lower`. Each metric rule must contain `max_regression`, `max_regression_percent`, or both; thresholds must be finite and non-negative. If both are present, the metric must satisfy both limits. Unexpected operational failures use exit code `1`.

Python exposes the same workflow through `record_evaluation`, `list_evaluations`, `get_evaluation`, `compare_evaluations`, `evaluate_gate`, and `export_evaluations`.

## Python API

```python
from promptledger import PromptLedger

ledger = PromptLedger()
ledger.init()

ledger.add("summary", "Summarize the document in 3 bullets.")
ledger.add("summary", "Summarize the document in 5 concise bullets.")

ledger.record_evaluation(
    prompt_id="summary",
    ref=1,
    suite="support-v1",
    model="test-model",
    metrics={"accuracy": 0.84, "latency_ms": 380},
)
ledger.record_evaluation(
    prompt_id="summary",
    ref=2,
    suite="support-v1",
    model="test-model",
    metrics={"accuracy": 0.87, "latency_ms": 410},
)

comparison = ledger.compare_evaluations(
    "summary", 1, 2, suite="support-v1", model="test-model"
)
print(comparison.metrics)
```

Refs may be integer versions, numeric strings, or labels. Evaluation runs always store the resolved concrete version.

## Core concepts

### Prompt metadata

Each prompt version can store:

* `reason`
* `author`
* `tags`
* `env` (`dev`, `staging`, `prod`)
* `collection` (free-form grouping such as `chunking-lab` or `support-bot`)
* `role` (`system`, `user`, `template`, `modelfile`, `eval`)
* `metrics` (legacy per-version metrics, still supported for backward compatibility)

Benchmark history belongs in dedicated evaluation runs rather than prompt-version `metrics`.

This turns raw text history into a lightweight audit trail.

### Faster iteration with `--quick`

Use `--quick` when you are iterating on an existing prompt and want to avoid retyping metadata on every version.

```bash
promptledger add --id onboarding --file ./prompts/onboarding.txt --quick
promptledger add --id onboarding --file ./prompts/onboarding.txt --quick --env staging
promptledger add --id onboarding --file ./prompts/onboarding.txt --quick --role eval
```

Behavior:

* PromptLedger looks up the latest version for the same prompt id.
* It reuses safe metadata defaults from that latest version, including `author`, `tags`, `env`, `collection`, and `role`.
* Any explicitly provided CLI argument overrides the inherited value.
* The command still creates a normal new prompt version through the standard `add` flow.
* If no previous version exists, `--quick` falls back to normal `add` behavior.
* If the content is unchanged, PromptLedger keeps the existing no-op behavior and does not create a duplicate version.

### Lightweight prompt grouping

PromptLedger supports a small organizational layer on top of version metadata:

* `collection` is an optional free-form grouping name for related prompts
* `role` is an optional built-in prompt role

Supported roles:

* `system`
* `user`
* `template`
* `modelfile`
* `eval`

Examples:

```bash
promptledger add --id chunk-clunker --text "..." --collection chunking-lab --role system
promptledger list --collection chunking-lab
promptledger list --collection chunking-lab --role eval
promptledger search --role modelfile
promptledger search --collection chunking-lab --role system
```

### Labels

Labels are human-readable pointers to specific prompt versions. Use them to track active releases such as `prod`, `staging`, or `latest` without creating new prompt versions.

Every label change is recorded in an append-only label history log.

```bash
promptledger label set --id onboarding --version 7 --name prod
promptledger label set --id onboarding --version 9 --name staging
promptledger label get --id onboarding --name prod
promptledger label list --id onboarding
promptledger label history --id onboarding
promptledger status --id onboarding
```

### Markers

Markers are semantic annotations attached to a specific version. Unlike labels, they do not move and they do not act as release pointers.

Use labels for release-style pointers such as `prod`, `staging`, and `latest`.

Use markers for version-attached meaning:

* `stable` for a reliable baseline worth returning to
* `milestone` for an important checkpoint in the prompt's evolution

A prompt can have multiple `stable` versions and multiple `milestone` versions across its history. A single version can have one marker, both markers, or none.

```bash
promptledger marker set --id onboarding --version 7 --name stable
promptledger marker set --id onboarding --version 7 --name milestone
promptledger marker show --id onboarding --version 7
promptledger marker list --id onboarding
promptledger marker remove --id onboarding --version 7 --name milestone

promptledger stable --id onboarding
promptledger milestone --id onboarding --version 7
```

`promptledger show` includes markers for the selected version, and `promptledger list --id <prompt_id>` surfaces marker information inline for marked versions.

### Prompt reviews

Prompt review is a small, local-first release and regression review workflow. It compares two explicit versions or labels, resolves them to concrete versions, and produces:

* heuristic semantic summary notes
* deterministic metadata changes
* label context for compared refs
* warning flags for likely review hotspots

The semantic summary is rule-based only. It does not call external APIs and stays intentionally conservative when a change is noisy or ambiguous.

```bash
promptledger review --id onboarding --from prod --to staging
promptledger diff --id onboarding --from 7 --to 9 --mode summary
promptledger export review --id onboarding --from prod --to staging --format md --out onboarding_review.md
```

#### Concise review output example

```text
Prompt Review: onboarding
From: prod -> v7
To: staging -> v9

Semantic summary
- Constraints tightened.
- Output format changed from bullets to json.

Metadata changes
- `env`: prod -> staging
```

#### Markdown export example

```md
# Prompt Review: `onboarding`

## Compared refs

- From: `prod` -> `v7`
- To: `staging` -> `v9`
```

## Recommended release workflow

### 1. Identify scope

* `promptledger list --id <prompt_id>` to inspect recent versions
* `promptledger label list --id <prompt_id>` to inspect active releases
* `promptledger marker list --id <prompt_id>` to inspect stable and milestone versions

### 2. Review the change

* `promptledger diff --id <prompt_id> --from <old> --to <new>`
* `promptledger diff --id <prompt_id> --from <old> --to <new> --mode summary`
* `promptledger review --id <prompt_id> --from <old> --to <new>`

Focus on intent, tone, structure, constraints, and formatting expectations.

### 3. Verify metadata

* `promptledger show --id <prompt_id> --version <new>`

Confirm that `reason`, `author`, `tags`, `env`, `collection`, `role`, and `metrics` match the change.

### 4. Validate safety

* Look for accidental secrets or credentials.
* Ensure sensitive data is not embedded in prompt text.

### 5. Evaluate

* `promptledger eval record --id <prompt_id> --ref <new> --file evaluation-result.json`
* `promptledger eval compare --id <prompt_id> --from <old> --to <new> --suite <suite>`
* Metrics may be imported from external benchmarks or recorded by explicitly invoked optional providers. Substring checks are smoke tests, not semantic benchmarks.

### 6. Gate

* `promptledger eval gate --id <prompt_id> --from <old> --to <new> --policy promptledger-gate.json`
* The gate decides whether configured absolute and percentage regression limits are acceptable.

### 7. Promote with labels

* In the dashboard Release Manager, guarded promotion rechecks the policy against concrete versions and matching nonempty dataset hashes before moving an existing label.
* `promptledger label set --id <prompt_id> --version <new> --name <label>` moves a label manually and is **not guarded**. A separate CLI gate does not enforce a subsequent manual label update.

### 8. Annotate important versions with markers

* `promptledger stable --id <prompt_id> --version <new>` to mark a reliable baseline
* `promptledger milestone --id <prompt_id> --version <new>` to mark a turning point
* Markers are historical annotations, not release-routing pointers.

## Storage and security

### Newline normalization

* Line endings are normalized to LF for hashing and diffing.
* CRLF and LF content are treated as the same prompt content.
* Review summaries avoid fake changes caused only by line-ending differences.

### Storage location

* Inside a Git repository: `<repo_root>/.promptledger/promptledger.db`
* Outside Git: `<cwd>/.promptledger/promptledger.db`
* Environment override: `PROMPTLEDGER_HOME=/custom/path`
* Explicit override: `PromptLedger(db_path="/abs/path/to.db")`

### Export determinism

* CSV exports use a stable column order.
* JSONL exports use sorted keys.
* Evaluation JSONL exports use deterministic newest-first record ordering and sorted JSON keys.
* Repeated exports of the same data are byte-identical.
* Review markdown export is deterministic for the same input.

### Security

Core stores prompts locally. Explicitly invoking optional providers can send prompt data to external services; a local model server can also forward requests remotely. Review the selected endpoint and provider privacy policies. Remote API calls may incur charges. Never store credentials in prompt text or options files; use the documented environment variables. Heuristic secret detection is not a comprehensive secret scanner. `--no-secret-warn` suppresses a CLI warning, not the plugin secret guard. Plugins are trusted code and not sandboxed. Never expose the dashboard through a proxy or port forward.

## Development

From a complete repository checkout, install the test extra with `python -m pip install -e ".[test]"`, then run `python -m pytest`.

## Legacy UI note

* `promptledger ui` still launches the old Streamlit viewer when `promptledger[ui]` is installed.
* The Streamlit viewer is deprecated in favor of `promptledger dashboard`.
