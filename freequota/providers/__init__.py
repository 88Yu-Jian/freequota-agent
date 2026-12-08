"""Provider adapters for the supported upstream platforms."""

from .base import ChatResult, Message, Provider
from .registry import build_all, build_provider
from .specs import SPECS, SPECS_BY_NAME, ProviderSpec

__all__ = [
    "ChatResult",
    "Message",
    "Provider",
    "ProviderSpec",
    "SPECS",
    "SPECS_BY_NAME",
    "build_all",
    "build_provider",
]
