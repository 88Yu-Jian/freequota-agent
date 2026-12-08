"""The agent loop.

Order of operations for every request:

1. try the keyless built-in tools (weather, translate, search, image, ...) so
   simple tasks never touch an LLM quota;
2. otherwise call the LLM providers in route order, failing over to the next
   platform when one errors out or runs out of free quota;
3. let the model call a tool through a small directive syntax and feed the
   result back for a final answer.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Sequence

from .config import Config
from .errors import NoProviderAvailable
from .providers.base import Provider
from .quota import QuotaTracker
from .router import CircuitBreaker, Router
from .tools.registry import ToolRegistry

DIRECTIVE = re.compile(r"\[\[tool:([a-z_]+)\s*(\{.*?\}|\[.*?\])\]\]", re.S)

BASE_SYSTEM_PROMPT = """你是 freequota-agent，一个只使用各平台免费额度的个人助理 Agent。

规则：
- 用提问者的语言回答，默认简体中文。
- 回答简洁、有条理，能给结论就别长篇大论。
- 如果需要实时数据、翻译或生成图片，可以在回答中插入一条工具指令，例如：
  [[tool:weather {"location": "北京"}]]
  [[tool:search {"query": "上海今日新闻"}]]
  可用工具：{tools}
- 没有必要调用工具时，直接给答案，不要输出工具指令。"""


class Agent:
    """Coordinates tools, providers, quota accounting and failover."""

    def __init__(
        self,
        config: Config,
        quota: QuotaTracker,
        router: Router,
        tools: ToolRegistry,
        temperature: float = 0.4,
    ) -> None:
        self.config = config
        self.quota = quota
        self.router = router
        self.tools = tools
        self.temperature = temperature

    # -- prompt ---------------------------------------------------------
    def system_prompt(self) -> str:
        tools = "\n".join(f"- {tool.usage_hint()}" for tool in self.tools.all())
        return BASE_SYSTEM_PROMPT.replace("{tools}", tools)

    # -- main entry point ----------------------------------------------
    def run(
        self,
        prompt: str,
        prefer: str | None = None,
        max_steps: int | None = None,
        allow_tools: bool = True,
        temperature: float | None = None,
    ) -> dict[str, Any]:
        max_steps = max_steps or int(self.config.preferences.get("max_steps", 4))
        timeout = int(self.config.preferences.get("timeout", 60))
        steps: list[dict[str, Any]] = []
        failed: set[str] = set()

        if allow_tools:
            matched = self.tools.match(prompt)
            if matched:
                tool, args = matched
                result = self.tools.run(tool.name, args)
                steps.append(
                    {
                        "type": "tool",
                        "name": tool.name,
                        "args": args,
                        "ok": result.ok,
                        "result": result.content or result.error,
                    }
                )
                if result.ok:
                    return {
                        "answer": result.content,
                        "source": f"tool:{tool.name}",
                        "provider": result.provider,
                        "model": "",
                        "tokens": 0,
                        "steps": steps,
                    }

        messages: list[dict[str, str]] = [
            {"role": "system", "content": self.system_prompt()},
            {"role": "user", "content": prompt},
        ]
        last_answer = ""
        last_error = ""
        errors: list[str] = []

        for _ in range(max(1, max_steps)):
            plans = self.router.plan("llm", prefer=prefer, exclude=failed)
            if not plans:
                detail = "｜".join(errors) if errors else (last_error or "")
                raise NoProviderAvailable(
                    "没有可用的免费平台：额度已用尽、配置缺失或全部失败"
                    + (f"（{detail}）" if detail else "")
                )
            for plan in plans:
                provider: Provider = plan.provider
                try:
                    result = provider.chat(
                        messages,
                        temperature=self.temperature if temperature is None else temperature,
                        timeout=timeout,
                    )
                except Exception as exc:
                    failed.add(provider.name)
                    self.router.note_failure(provider.name)
                    if getattr(exc, "connection_error", False):
                        self.router.note_unreachable(provider.name)
                    self.quota.record(provider.name, ok=False)
                    last_error = f"{provider.name}: {exc}"
                    errors.append(last_error)
                    steps.append(
                        {
                            "type": "llm",
                            "provider": provider.name,
                            "ok": False,
                            "result": last_error,
                        }
                    )
                    continue

                self.router.note_success(provider.name)
                self.quota.record(provider.name, tokens=result.tokens, ok=True)
                last_answer = result.text
                steps.append(
                    {
                        "type": "llm",
                        "provider": provider.name,
                        "model": result.model,
                        "ok": True,
                        "tokens": result.tokens,
                        "latency_ms": result.latency_ms,
                        "result": result.text,
                    }
                )

                directive = DIRECTIVE.search(result.text)
                if directive and allow_tools:
                    name = directive.group(1)
                    raw = directive.group(2)
                    try:
                        args = json.loads(raw)
                    except ValueError:
                        args = {}
                    if not isinstance(args, dict):
                        args = {}
                    tool_result = self.tools.run(name, args)
                    steps.append(
                        {
                            "type": "tool",
                            "name": name,
                            "args": args,
                            "ok": tool_result.ok,
                            "result": tool_result.content or tool_result.error,
                        }
                    )
                    feedback = tool_result.content or tool_result.error or "(无结果)"
                    messages.append({"role": "assistant", "content": result.text})
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                f"工具 {name} 返回：\n{feedback}\n"
                                "请基于以上结果给出最终答案，不要再输出工具指令。"
                            ),
                        }
                    )
                    break

                return {
                    "answer": result.text,
                    "source": f"llm:{provider.name}",
                    "provider": provider.name,
                    "model": result.model,
                    "tokens": result.tokens,
                    "steps": steps,
                }
            else:
                continue

        return {
            "answer": last_answer or f"所有免费平台都调用失败：{last_error}",
            "source": "error",
            "provider": "",
            "model": "",
            "tokens": 0,
            "steps": steps,
            "error": last_error,
        }
