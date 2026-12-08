"""A tiny scripted demo of the agent.

Run it with:
    python examples/demo.py

No API key is required for the tool parts; the LLM part is skipped when no
provider is configured.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from freequota import create_agent  # noqa: E402


def main() -> int:
    agent = create_agent()

    print("== 可用平台 ==")
    for provider in agent.router.providers.values():
        if provider.is_ready():
            print(f"  {provider.name}: {provider.model} ({provider.spec.free_notes})")

    print("\n== 免费工具（不消耗 LLM 额度）==")
    for tool_name, args in (
        ("weather", {"location": "北京", "days": 1}),
        ("calc", {"expression": "1024 * 768 * 3"}),
    ):
        result = agent.tools.run(tool_name, args)
        print(f"  {tool_name}: ok={result.ok} {result.content.splitlines()[0][:80] if result.content else result.error}")

    print("\n== LLM 路由 ==")
    plans = agent.router.plan("llm")
    if not plans:
        print("  没有已配置的平台，填写 .env 任意一个 Key 即可使用。")
    else:
        for plan in plans:
            print(f"  {plan.provider.name}: {plan.reason}")

    answer = agent.run("用一句话说明什么是向量数据库", allow_tools=False)
    print("\n== 回答 ==")
    print(answer["answer"][:500])
    print(json.dumps({k: answer[k] for k in ("source", "provider", "tokens")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
