"""Public, capability-specific DTOs. No database or host objects are passed."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Mapping

@dataclass(frozen=True)
class PromptSnapshot:
    prompt_id: str
    version: int
    content: str
    content_hash: str
    role: str | None = None

@dataclass(frozen=True)
class ImportRequest:
    source: str
    options: Mapping[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class ImportedPrompt:
    content: str
    role: str | None = None
    reason: str | None = None

@dataclass(frozen=True)
class ExportRequest:
    prompt: PromptSnapshot
    destination: str
    options: Mapping[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class EvaluationRequest:
    prompt: PromptSnapshot
    options: Mapping[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class EvaluationResult:
    suite: str
    metrics: dict[str, int | float]
    model: str | None = None
    dataset_hash: str | None = None
    metadata: dict[str, Any] | None = None

@dataclass(frozen=True)
class PublishRequest:
    prompt: PromptSnapshot
    destination: str
    options: Mapping[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class OperationResult:
    destination: str
    metadata: dict[str, Any] = field(default_factory=dict)

class PromptImporter(ABC):
    @abstractmethod
    def import_prompt(self, request: ImportRequest) -> ImportedPrompt: ...

class PromptExporter(ABC):
    @abstractmethod
    def export_prompt(self, request: ExportRequest) -> OperationResult: ...

class EvaluationProvider(ABC):
    @abstractmethod
    def evaluate(self, request: EvaluationRequest) -> EvaluationResult: ...

class ArtifactPublisher(ABC):
    @abstractmethod
    def publish(self, request: PublishRequest) -> OperationResult: ...

class RegistryProvider(PromptImporter, ArtifactPublisher):
    """Registry import and publish capabilities."""

class HealthcheckProvider(ABC):
    @abstractmethod
    def healthcheck(self, options: Mapping[str, Any]) -> dict[str, Any]: ...
