# Integration guide

The local Core has no mandatory third-party runtime dependencies. Install only the providers you want:

```sh
python -m pip install promptledger-ollama
python -m pip install promptledger-promptfoo
python -m pip install promptledger-mlflow
python -m pip install promptledger-huggingface
python -m pip install promptledger-openai-compatible
```

From a source checkout, install Core with `python -m pip install -e .` and any provider with `python -m pip install -e ./plugins/<name>` instead. The provider distributions target Core 0.8.x.

```sh
promptledger plugins list
promptledger plugins doctor
promptledger plugins validate ollama --confirm
promptledger plugins run ollama healthcheck --confirm
```

Initialize a workspace before data operations. Existing integration command names remain supported, but require the corresponding optional package:

```sh
promptledger integrations ollama-import --id model --file Modelfile
promptledger integrations ollama-export --id model --ref 1 --file Modelfile.export
promptledger integrations ollama-test --id greeting --ref 1 --model qwen3:4b --expected Hello --confirm
promptledger integrations promptfoo-import --id greeting --ref 1 --file report.json
promptledger integrations artifact --id greeting --ref 1
promptledger integrations mlflow-import --id greeting --uri prompts:/greeting/1 --confirm
promptledger integrations mlflow-publish --id greeting --ref 1 --name greeting --confirm
promptledger integrations hf-publish --id greeting --ref 1 --repo account/private-dataset --confirm
```

The artifact command is part of Core. Ollama evaluation is a literal substring test, not a semantic quality benchmark. Promptfoo report binding is user-selected. Remote adapters require configured credentials/endpoints. The release changelog records smoke tests for local/loopback MLflow, private Hugging Face publishing, DeepSeek and OpenRouter; this is not blanket compatibility certification. See the [Plugin SDK guide](plugin-sdk.md) for the typed interfaces, trust boundary, optional clients, activation and development instructions. No automatic network calls from Core; third-party Python plugins are not sandboxed.


## Provider reference

| Provider | Capabilities | Guide |
|---|---|---|
| Ollama | Import, export, evaluate, healthcheck | [Setup](../plugins/ollama/README.md) |
| Promptfoo | Evaluate (report import), healthcheck | [Setup](../plugins/promptfoo/README.md) |
| MLflow | Import, publish, healthcheck | [Setup](../plugins/mlflow/README.md) |
| Hugging Face | Publish, healthcheck | [Setup](../plugins/huggingface/README.md) |
| OpenAI-compatible | Evaluate, healthcheck | [Setup](../plugins/openai-compatible/README.md) |

All provider packages target `promptledger>=0.8,<0.9`. Provider installation is separate from execution. The example community plugin is a source-checkout example, not one of the five provider distributions.

## Plugin lifecycle

```sh
promptledger plugins list
promptledger plugins doctor
promptledger plugins info ollama --confirm
promptledger plugins conformance ollama --confirm
promptledger plugins enable ollama
promptledger plugins disable ollama
```

The final command disables that provider in the current workspace; re-enable it before invoking it again. Listing and doctor use metadata only. Validation and conformance load trusted Python code; neither verifies runtime safety. See the [SDK guide](plugin-sdk.md).
