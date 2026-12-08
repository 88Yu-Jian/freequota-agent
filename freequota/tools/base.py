"""Tool abstractions: the keyless, zero-quota side of the agent."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    """The outcome of a tool call."""

    ok: bool = True
    content: str = ""
    data: Any = None
    provider: str = ""
    error: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "content": self.content,
            "provider": self.provider,
            "error": self.error,
        }


class Tool:
    """A capability that can run without spending any LLM quota."""

    name = "tool"
    description = ""
    args: tuple[str, ...] = ()
    free: bool = True

    def run(self, args: dict[str, Any]) -> ToolResult:
        raise NotImplementedError

    def match(self, text: str) -> dict[str, Any] | None:
        """Return arguments when the prompt clearly targets this tool."""

        return None

    def usage_hint(self) -> str:
        args = ", ".join(self.args)
        return f"{self.name}({args}) - {self.description}"
