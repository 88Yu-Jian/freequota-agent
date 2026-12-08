"""Exception types used across freequota."""

from __future__ import annotations


class FreeQuotaError(Exception):
    """Base class for every error raised by this project."""


class ConfigError(FreeQuotaError):
    """Raised when the local configuration is missing or malformed."""


class ProviderError(FreeQuotaError):
    """Raised when an upstream provider call fails."""

    def __init__(self, message: str, status: int | None = None, provider: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.provider = provider


class QuotaExhausted(ProviderError):
    """Raised when a provider's free tier has no quota left."""


class ToolError(FreeQuotaError):
    """Raised when a built-in tool cannot fulfil a request."""


class NoProviderAvailable(FreeQuotaError):
    """Raised when no configured provider can serve a request."""
