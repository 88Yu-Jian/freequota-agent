"""Image generation providers (free tier, no key required)."""

from __future__ import annotations

import urllib.parse
from typing import Any

from .base import Provider


class PollinationsImageProvider(Provider):
    """Pollinations text-to-image: no API key, rate limited."""

    capability = "image"

    def build_url(
        self,
        prompt: str,
        width: int = 1024,
        height: int = 1024,
        seed: int | None = None,
        model: str | None = None,
    ) -> str:
        base = self.config.base_url.rstrip("/")
        quoted = urllib.parse.quote(prompt, safe="")
        query: dict[str, Any] = {
            "width": width,
            "height": height,
            "nologo": "true",
            "model": model or self.model or "flux",
        }
        if seed is not None:
            query["seed"] = seed
        return f"{base}/{quoted}?{urllib.parse.urlencode(query)}"

    def generate(
        self,
        prompt: str,
        width: int = 1024,
        height: int = 1024,
        seed: int | None = None,
        model: str | None = None,
    ) -> str:
        return self.build_url(prompt, width=width, height=height, seed=seed, model=model)
