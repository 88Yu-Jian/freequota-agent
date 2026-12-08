"""Local bookkeeping of how much of each free tier has been consumed.

The tracker never talks to the platforms: it counts what this machine used
today so the router can avoid burning a provider that is already exhausted,
and so the user can see where the free budget went.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional


@dataclass
class ProviderUsage:
    """Usage of one provider during the current day."""

    requests: int = 0
    failures: int = 0
    tokens: int = 0
    images: int = 0
    last_used: str = ""
    ratelimit_remaining: Optional[int] = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "requests": self.requests,
            "failures": self.failures,
            "tokens": self.tokens,
            "images": self.images,
            "last_used": self.last_used,
            "ratelimit_remaining": self.ratelimit_remaining,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProviderUsage":
        remaining = data.get("ratelimit_remaining")
        return cls(
            requests=int(data.get("requests", 0) or 0),
            failures=int(data.get("failures", 0) or 0),
            tokens=int(data.get("tokens", 0) or 0),
            images=int(data.get("images", 0) or 0),
            last_used=str(data.get("last_used", "") or ""),
            ratelimit_remaining=None if remaining is None else int(remaining),
        )


class QuotaTracker:
    """A tiny JSON-file backed usage ledger, one bucket per provider."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._data: dict[str, Any] = {}

    # -- persistence ----------------------------------------------------
    def _load(self) -> dict[str, Any]:
        if self._data:
            return self._data
        today = date.today().isoformat()
        data: dict[str, Any] = {"day": today, "providers": {}}
        if self.path.is_file():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raw = {}
            if isinstance(raw, dict) and raw.get("day") == today:
                data = raw
                data.setdefault("providers", {})
        self._data = data
        return self._data

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self._data, ensure_ascii=False, indent=2)
        handle = tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=str(self.path.parent), delete=False, suffix=".tmp"
        )
        try:
            with handle:
                handle.write(payload)
            os.replace(handle.name, self.path)
        except OSError:
            try:
                os.unlink(handle.name)
            except OSError:
                pass
            raise

    # -- queries --------------------------------------------------------
    def _bucket(self, provider: str) -> ProviderUsage:
        providers = self._load().setdefault("providers", {})
        raw = providers.get(provider) or {}
        return ProviderUsage.from_dict(raw)

    def usage(self, provider: str) -> ProviderUsage:
        return self._bucket(provider)

    def used_today(self, provider: str) -> int:
        return self._bucket(provider).requests

    def remaining(self, provider: str, limit: Optional[int]) -> Optional[int]:
        """Remaining requests for today, or None when the limit is unknown."""

        if limit is None:
            return None
        remaining = limit - self._bucket(provider).requests
        return max(remaining, 0)

    def is_exhausted(self, provider: str, limit: Optional[int]) -> bool:
        remaining = self.remaining(provider, limit)
        return remaining is not None and remaining <= 0

    def report(self, limits: Optional[dict[str, Optional[int]]] = None) -> list[dict[str, Any]]:
        """A per-provider usage report, newest usage first."""

        limits = limits or {}
        providers = self._load().get("providers", {})
        rows: list[dict[str, Any]] = []
        for name, raw in providers.items():
            usage = ProviderUsage.from_dict(raw or {})
            limit = limits.get(name)
            rows.append(
                {
                    "provider": name,
                    "requests": usage.requests,
                    "failures": usage.failures,
                    "tokens": usage.tokens,
                    "images": usage.images,
                    "last_used": usage.last_used,
                    "daily_limit": limit,
                    "remaining": None if limit is None else max(limit - usage.requests, 0),
                    "exhausted": bool(limit is not None and usage.requests >= limit),
                }
            )
        rows.sort(key=lambda row: (-row["requests"], row["provider"]))
        return rows

    # -- mutations ------------------------------------------------------
    def record(
        self,
        provider: str,
        tokens: int = 0,
        ok: bool = True,
        images: int = 0,
        ratelimit_remaining: Optional[int] = None,
    ) -> ProviderUsage:
        self._load()
        providers = self._data.setdefault("providers", {})
        usage = ProviderUsage.from_dict(providers.get(provider) or {})
        usage.requests += 1
        if not ok:
            usage.failures += 1
        usage.tokens += max(int(tokens or 0), 0)
        usage.images += max(int(images or 0), 0)
        usage.last_used = datetime.now().isoformat(timespec="seconds")
        if ratelimit_remaining is not None:
            usage.ratelimit_remaining = int(ratelimit_remaining)
        providers[provider] = usage.as_dict()
        self._save()
        return usage

    def reset(self, provider: Optional[str] = None) -> None:
        self._load()
        if provider is None:
            self._data["providers"] = {}
        else:
            self._data.setdefault("providers", {}).pop(provider, None)
        self._save()

    @property
    def day(self) -> str:
        return str(self._load().get("day"))
