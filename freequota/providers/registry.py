"""Turn configuration into ready-to-use provider objects."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .base import Provider
from .llm import (
    CloudflareProvider,
    GeminiProvider,
    HuggingFaceProvider,
    OpenAICompatibleProvider,
    PollinationsTextProvider,
)
from .media import PollinationsImageProvider

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from ..config import ProviderConfig


def build_provider(config: "ProviderConfig") -> Provider:
    """Instantiate the right adapter for one configured provider."""

    spec = config.spec
    if spec.kind == "image":
        return PollinationsImageProvider(config)
    style = spec.api_style
    if style == "gemini":
        return GeminiProvider(config)
    if style == "cloudflare":
        return CloudflareProvider(config)
    if style == "huggingface":
        return HuggingFaceProvider(config)
    if style == "pollinations_text":
        return PollinationsTextProvider(config)
    return OpenAICompatibleProvider(config)


def build_all(configs: dict) -> dict:
    return {name: build_provider(cfg) for name, cfg in configs.items()}
