"""Provider abstractions shared by every upstream platform."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Sequence

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from ..config import ProviderConfig

Message = dict[str, str]


@dataclass
class ChatResult:
    """The outcome of a single chat completion."""

    text: str
    provider: str
    model: str = ""
    tokens: int = 0
    latency_ms: int = 0
    raw: dict[str, Any] = field(default_factory=dict)


class Provider:
    """Base class for an upstream platform."""

    capability = "llm"

    def __init__(self, config: "ProviderConfig") -> None:
        self.config = config

    @property
    def name(self) -> str:
        return self.config.spec.name

    @property
    def spec(self):
        return self.config.spec

    @property
    def model(self) -> str:
        return self.config.model or self.spec.model

    def is_ready(self) -> bool:
        return self.config.is_ready()

    def chat(self, messages: Sequence[Message], **kwargs: Any) -> ChatResult:
        raise NotImplementedError

    def describe(self) -> dict[str, Any]:
        spec = self.spec
        return {
            "name": spec.name,
            "label": spec.label,
            "kind": spec.kind,
            "model": self.model,
            "ready": self.is_ready(),
            "requires_key": spec.requires_key,
            "env_key": spec.env_key,
            "daily_limit": spec.daily_limit,
            "rpm": spec.rpm,
            "priority": spec.priority,
            "free_notes": spec.free_notes,
            "signup_url": spec.signup_url,
        }
