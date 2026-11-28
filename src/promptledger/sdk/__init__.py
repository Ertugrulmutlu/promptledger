"""Public plugin contract, API version 1. Plugins are trusted Python code."""
from dataclasses import dataclass
from typing import Any, Mapping
from abc import ABC, abstractmethod
import re

API_VERSION = 1
ENTRY_POINT_GROUP = 'promptledger.plugins'
CAPABILITIES = frozenset({'import', 'export', 'evaluate', 'publish', 'healthcheck'})

@dataclass(frozen=True)
class PluginManifest:
    name: str
    version: str
    capabilities: tuple[str, ...]
    api_version: int = API_VERSION

    def validate(self):
        if not isinstance(self.name, str) or not re.fullmatch(r'[a-z][a-z0-9-]*', self.name):
            raise ValueError('Invalid plugin name')
        if not isinstance(self.version, str) or not self.version.strip():
            raise ValueError('Plugin version required')
        if type(self.api_version) is not int or self.api_version != API_VERSION:
            raise ValueError('Incompatible plugin API version')
        if not isinstance(self.capabilities, tuple) or not self.capabilities or not all(isinstance(c, str) and c in CAPABILITIES for c in self.capabilities):
            raise ValueError('Invalid plugin capabilities')
        if len(set(self.capabilities)) != len(self.capabilities):
            raise ValueError('Duplicate capabilities')

@dataclass(frozen=True)
class PluginContext:
    ledger: Any
    confirmed: bool = False

    def require_confirmation(self):
        if not self.confirmed:
            raise ValueError('Explicit confirmation required (--confirm)')

class Integration(ABC):
    manifest: PluginManifest

    @abstractmethod
    def run(self, capability: str, context: PluginContext, options: Mapping[str, Any]) -> Any:
        """Execute a declared capability; return a JSON-serializable result."""

__all__ = ['API_VERSION', 'ENTRY_POINT_GROUP', 'CAPABILITIES', 'PluginManifest', 'PluginContext', 'Integration', 'PluginRegistry']

from .contracts import (
    PromptSnapshot, ImportRequest, ImportedPrompt, ExportRequest,
    EvaluationRequest, EvaluationResult, PublishRequest, OperationResult,
    PromptImporter, PromptExporter, EvaluationProvider, ArtifactPublisher,
    RegistryProvider, HealthcheckProvider,
)

class TypedIntegration(Integration):
    """Preferred SDK contract. Dispatch belongs to the host, not plugins."""
    def run(self, capability, context, options):
        raise ValueError('Typed integrations must be invoked via PluginRegistry.invoke')

__all__ += ['TypedIntegration', 'PromptSnapshot', 'ImportRequest', 'ImportedPrompt',
    'ExportRequest', 'EvaluationRequest', 'EvaluationResult', 'PublishRequest',
    'OperationResult', 'PromptImporter', 'PromptExporter', 'EvaluationProvider',
    'ArtifactPublisher', 'RegistryProvider', 'HealthcheckProvider']

from .registry import PluginRegistry
