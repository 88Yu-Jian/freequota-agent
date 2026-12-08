"""A small registry of tools plus intent matching."""

from __future__ import annotations

from typing import Any, Iterable, Sequence

from .base import Tool, ToolResult


class ToolRegistry:
    """Holds the tools and finds the one that fits a prompt."""

    def __init__(self, tools: Iterable[Tool] | None = None) -> None:
        self._tools: dict[str, Tool] = {t.name: t for t in (tools or [])}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def names(self) -> list[str]:
        return sorted(self._tools)

    def all(self) -> list[Tool]:
        """The registered tool objects, in registration order."""

        return list(self._tools.values())

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def describe(self) -> list[dict[str, Any]]:
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "args": list(tool.args),
                "free": tool.free,
            }
            for tool in self._tools.values()
        ]

    def match(self, prompt: str) -> tuple[Tool, dict[str, Any]] | None:
        """Find the first tool whose intent pattern fits the prompt."""

        for tool in self._tools.values():
            try:
                args = tool.match(prompt)
            except Exception:
                args = None
            if args:
                return tool, args
        return None

    def run(self, name: str, args: dict[str, Any]) -> ToolResult:
        tool = self.get(name)
        if tool is None:
            return ToolResult(ok=False, content="", error=f"未知工具：{name}")
        try:
            return tool.run(args)
        except Exception as exc:
            return ToolResult(ok=False, content="", error=str(exc))
