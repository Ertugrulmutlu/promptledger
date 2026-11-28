"""Metadata-only discovery, explicit trusted execution and host-owned writes."""
from importlib import metadata
from dataclasses import asdict
import json
from . import (ENTRY_POINT_GROUP, Integration, PluginManifest, PluginContext,
    TypedIntegration, PromptSnapshot, ImportRequest, ImportedPrompt, ExportRequest,
    EvaluationRequest, EvaluationResult, PublishRequest, OperationResult,
    PromptImporter, PromptExporter, EvaluationProvider, ArtifactPublisher, HealthcheckProvider)
from .state import PluginState

INTERFACES = {'import': PromptImporter, 'export': PromptExporter,
    'evaluate': EvaluationProvider, 'publish': ArtifactPublisher, 'healthcheck': HealthcheckProvider}

class PluginRegistry:
    def __init__(self, entries=None, state=None):
        self._entries = {}
        self.state = state
        for entry in metadata.entry_points(group=ENTRY_POINT_GROUP) if entries is None else entries:
            self._entries.setdefault(entry.name, []).append(entry)

    def list(self, *, include_state=True):
        states = self.state.read() if self.state and include_state else {}
        return [{'name': name, 'status': 'conflict' if len(entries)!=1 else
            ('enabled' if states.get(name) is True else 'disabled' if states.get(name) is False else 'available')}
            for name, entries in sorted(self._entries.items())]

    def _entry(self, name):
        entries = self._entries.get(name, [])
        if len(entries) != 1:
            raise ValueError(f'Plugin {name!r} is missing or ambiguous; install its optional package first')
        return entries[0]

    def set_enabled(self, name, enabled):
        self._entry(name)
        if self.state is None:
            raise ValueError('No workspace plugin state configured')
        self.state.set(name, enabled)

    def load(self, name):
        factory = self._entry(name).load()
        plugin = factory()
        if not isinstance(plugin, Integration) or not isinstance(getattr(plugin, 'manifest', None), PluginManifest):
            raise ValueError('Plugin must implement Integration and declare a PluginManifest')
        plugin.manifest.validate()
        if plugin.manifest.name != name:
            raise ValueError('Entry point and manifest names differ')
        if isinstance(plugin, TypedIntegration):
            for capability in plugin.manifest.capabilities:
                if not isinstance(plugin, INTERFACES[capability]):
                    raise ValueError(f'Missing interface for {capability}')
        return plugin

    def _check(self, name, confirmed):
        if not confirmed:
            raise ValueError('Explicit confirmation required (--confirm)')
        if self.state is not None and self.state.read().get(name) is False:
            raise ValueError(f'Plugin {name!r} is disabled; enable it first')

    def run(self, name, capability, context, options):
        if not isinstance(context, PluginContext):
            raise TypeError('Expected PluginContext')
        return self.invoke(name, capability, context.ledger, options, context.confirmed)

    def invoke(self, name, capability, ledger, options, confirmed=False):
        self._check(name, confirmed)
        if not isinstance(options, dict):
            raise ValueError('Options must be a JSON object')
        plugin = self.load(name)
        if capability not in plugin.manifest.capabilities:
            raise ValueError(f'Unsupported capability: {capability}')
        if not isinstance(plugin, TypedIntegration):
            # Preview compatibility: legacy plugins get no direct ledger reference.
            if capability != 'healthcheck':
                raise ValueError('Legacy plugins must migrate to typed capabilities for data operations')
            return plugin.run(capability, PluginContext(None, True), options)
        if capability == 'healthcheck':
            result = plugin.healthcheck(options)
            if not isinstance(result, dict): raise ValueError('Expected healthcheck object')
            json.dumps(result, allow_nan=False)
            return result
        if ledger is None:
            raise ValueError('A workspace is required')
        from ..core import contains_secret
        opts = dict(options)
        def required(key):
            value = opts.pop(key, None)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'Nonempty {key} required')
            return value
        prompt_id = required('id')
        if capability == 'import':
            ledger._ensure_initialized()
            result = plugin.import_prompt(ImportRequest(required('source'), opts))
            if not isinstance(result, ImportedPrompt) or not isinstance(result.content, str):
                raise ValueError('Expected ImportedPrompt with text content')
            return ledger.add(prompt_id, result.content, role=result.role, reason=result.reason or f'{name} import')
        ref = opts.pop('ref', None)
        if type(ref) not in (int, str): raise ValueError('Prompt ref required')
        record = ledger.get(prompt_id, ledger.resolve_ref(prompt_id, ref).resolved_version)
        if record is None: raise ValueError('Prompt version not found')
        # Conservative heuristic, not a complete secret scanner. Local file operations also opt in.
        if contains_secret(record.content):
            raise ValueError('Possible secret detected; refusing to pass prompt to plugin')
        snapshot = PromptSnapshot(record.prompt_id, record.version, record.content, record.content_hash, record.role)
        if capability == 'evaluate':
            result = plugin.evaluate(EvaluationRequest(snapshot, opts))
            if not isinstance(result, EvaluationResult): raise ValueError('Expected EvaluationResult')
            return ledger.record_evaluation(prompt_id, record.version, result.suite, result.metrics,
                model=result.model, dataset_hash=result.dataset_hash, metadata=result.metadata)
        destination = required('destination')
        if capability == 'export':
            result = plugin.export_prompt(ExportRequest(snapshot, destination, opts))
        elif capability == 'publish':
            result = plugin.publish(PublishRequest(snapshot, destination, opts))
        else:
            raise ValueError(f'Unknown capability: {capability}')
        if not isinstance(result, OperationResult): raise ValueError('Expected OperationResult')
        json.dumps(asdict(result), allow_nan=False)
        return result
