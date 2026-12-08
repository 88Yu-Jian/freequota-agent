"""Configuration loading: environment variables plus an optional .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from .errors import ConfigError
from .providers.specs import SPECS, ProviderSpec

DEFAULT_HOME = Path.home() / ".freequota"


def save_dotenv(path: Path, values: dict[str, str]) -> None:
    """Merge key=value pairs into a .env file, keeping the other lines."""

    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    if path.is_file():
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
    pending = dict(values)
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.partition("=")[0].strip()
            if key in pending:
                value = pending.pop(key)
                if value:
                    out.append(f"{key}={value}")
                continue
        out.append(line)
    for key, value in pending.items():
        if value:
            out.append(f"{key}={value}")
    path.write_text("\n".join(out).strip() + "\n", encoding="utf-8")


def load_dotenv(path: Path) -> dict[str, str]:
    """Parse a .env file. Existing environment variables win."""

    values: dict[str, str] = {}
    if not path.is_file():
        return values
    try:
        content = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key.strip()] = value
    return values


@dataclass
class ProviderConfig:
    """Runtime configuration for a single provider."""

    spec: ProviderSpec
    api_key: str = ""
    account_id: str = ""
    model: str = ""
    enabled: bool = True

    @property
    def name(self) -> str:
        return self.spec.name

    @property
    def base_url(self) -> str:
        return self.spec.base_url

    @property
    def requires_key(self) -> bool:
        return bool(self.spec.env_key)

    def is_ready(self) -> bool:
        if not self.enabled:
            return False
        if self.spec.needs_account_id and not self.account_id:
            return False
        if self.requires_key and not self.api_key:
            return False
        return True


@dataclass
class Config:
    """Everything the agent needs to know about the local machine."""

    home: Path
    providers: dict[str, ProviderConfig] = field(default_factory=dict)
    preferences: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(
        cls,
        dotenv_path: Path | None = None,
        home: Path | None = None,
        env: Mapping[str, str] | None = None,
    ) -> "Config":
        env = os.environ if env is None else env

        file_values: dict[str, str] = {}

        def lookup(key: str, default: str = "") -> str:
            return env.get(key) or file_values.get(key, default)

        home_path = Path(home or env.get("FREEQUOTA_HOME", "") or DEFAULT_HOME)

        # 优先级：环境变量 > 当前目录 .env > 全局 ~/.freequota/.env
        candidates: list[Path] = []
        if dotenv_path is not None:
            candidates.append(dotenv_path)
        else:
            candidates.append(home_path / ".env")
            candidates.append(Path.cwd() / ".env")
            candidates.append(Path.cwd() / ".env.local")

        file_values: dict[str, str] = {}
        for candidate in candidates:
            file_values.update(load_dotenv(candidate))
        providers: dict[str, ProviderConfig] = {}
        for spec in SPECS:
            api_key = lookup(spec.env_key) if spec.env_key else ""
            account_id = lookup("CLOUDFLARE_ACCOUNT_ID") if spec.needs_account_id else ""
            model = lookup(f"{spec.name.upper()}_MODEL", spec.model)
            enabled = lookup(f"{spec.name.upper()}_ENABLED", "1") not in {"0", "false", "no"}
            providers[spec.name] = ProviderConfig(
                spec=spec,
                api_key=api_key.strip(),
                account_id=account_id.strip(),
                model=model.strip(),
                enabled=enabled,
            )

        preferences = {
            "prefer": lookup("FREEQUOTA_PREFER", ""),
            "order": lookup("FREEQUOTA_ORDER", ""),
            "max_steps": int(lookup("FREEQUOTA_MAX_STEPS", "4") or 4),
            "timeout": int(lookup("FREEQUOTA_TIMEOUT", "60") or 60),
        }
        return cls(home=home_path, providers=providers, preferences=preferences)

    def ready_providers(self, kind: str | None = None) -> list[ProviderConfig]:
        result = [p for p in self.providers.values() if p.is_ready()]
        if kind:
            result = [p for p in result if p.spec.kind == kind]
        return sorted(result, key=lambda p: p.spec.priority)

    def get(self, name: str) -> ProviderConfig:
        try:
            return self.providers[name]
        except KeyError as exc:
            raise ConfigError(f"unknown provider: {name}") from exc

    @property
    def usage_path(self) -> Path:
        return self.home / "usage.json"

    @property
    def state_path(self) -> Path:
        return self.home / "state.json"
