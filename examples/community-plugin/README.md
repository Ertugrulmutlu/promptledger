# Community plugin example — SDK v1

Install into the same environment as PromptLedger:

```sh
python -m pip install -e ./examples/community-plugin --no-deps
promptledger plugins list
promptledger plugins validate example --confirm
promptledger plugins run example healthcheck --confirm
```

Implement `TypedIntegration` and one or more capability interfaces. Register a zero-argument class or factory in the `promptledger.plugins` entry point group; its name must match the manifest. See [SDK guide](../../docs/plugin-sdk.md). The host supplies only a prompt snapshot, source/destination and explicitly provided options. The host writes imported prompts and evaluation results. Python plugins are trusted code, not sandboxed. The old preview `Integration.run` contract is supported only for healthcheck; migrate data operations to typed interfaces before publishing.
