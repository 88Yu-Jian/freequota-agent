"""Command line interface for freequota-agent."""

from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any, Sequence

from . import __version__, create_agent
from .errors import FreeQuotaError
from .providers.specs import SPECS


def _width(text: str) -> int:
    total = 0
    for char in text:
        total += 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1
    return total


def _pad(text: str, width: int) -> str:
    return text + " " * max(width - _width(text), 0)


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    widths = [_width(h) for h in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], _width(str(cell)))
    lines = [
        "  ".join(_pad(str(h), widths[i]) for i, h in enumerate(headers)),
        "  ".join("-" * widths[i] for i in range(len(headers))),
    ]
    for row in rows:
        lines.append("  ".join(_pad(str(c), widths[i]) for i, c in enumerate(row)))
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fqa",
        description="freequota-agent：只使用各平台免费额度的个人 Agent",
    )
    parser.add_argument("--version", action="version", version=f"freequota-agent {__version__}")
    parser.add_argument("--home", help="状态目录（默认 ~/.freequota）")
    parser.add_argument("--env-file", help="自定义 .env 文件路径")
    parser.add_argument("--prefer", help="优先使用的平台，例如 groq")
    parser.add_argument(
        "--order",
        help="自定义平台顺序，逗号分隔，例如 groq,zhipu,ark（填了就会覆盖默认优先级）",
    )

    sub = parser.add_subparsers(dest="command")

    chat = sub.add_parser("chat", help="与 Agent 对话，自动选择可用免费平台")
    chat.add_argument("prompt", nargs="*", help="你的问题（留空则进入交互模式）")
    chat.add_argument("--prefer", dest="chat_prefer", help="本次优先使用的平台")
    chat.add_argument("--no-tools", action="store_true", help="禁用内置工具，直接调用 LLM")
    chat.add_argument("--json", action="store_true", help="以 JSON 输出")
    chat.add_argument("--steps", action="store_true", help="打印每一步路由细节")

    weather = sub.add_parser("weather", help="查询天气（免费工具，不消耗 LLM 额度）")
    weather.add_argument("location", help="城市名，例如 北京")
    weather.add_argument("--days", type=int, default=3)

    translate = sub.add_parser("translate", help="翻译文本（免费工具）")
    translate.add_argument("text", help="待翻译文本")
    translate.add_argument("--to", default="zh", choices=["zh", "en"], help="目标语言")

    search = sub.add_parser("search", help="搜索资料（免费工具）")
    search.add_argument("query", help="关键词")

    image = sub.add_parser("image", help="生成图片（免费工具，返回链接）")
    image.add_argument("prompt", help="画面描述")
    image.add_argument("--width", type=int, default=1024)
    image.add_argument("--height", type=int, default=1024)

    providers = sub.add_parser("providers", help="列出支持的平台与免费额度")
    providers.add_argument("--json", action="store_true")

    quota = sub.add_parser("quota", help="查看今日额度消耗")
    quota.add_argument("--json", action="store_true")

    config_cmd = sub.add_parser(
        "config", help="添加 / 查看各平台的 API Key（保存在全局 ~/.freequota/.env）"
    )
    config_cmd.add_argument("--show", action="store_true", help="只显示已配置的 Key")
    config_cmd.add_argument("--clear", action="store_true", help="清空已保存的 Key")

    sub.add_parser("doctor", help="检查各平台配置是否就绪")

    reset = sub.add_parser("reset", help="清空本地用量记录")
    reset.add_argument("--provider", help="只清空某个平台")

    return parser


def _chat_interactive(agent, args) -> int:
    """交互模式：连续提问，Ctrl+C 或输入 exit/quit 退出。"""

    print("freequota-agent · 直接输入问题，Ctrl+C 或输入 exit/quit 退出。")
    print("提示：天气 / 翻译 / 搜索 / 画图 / 计算 这类请求不消耗任何模型额度。")
    print("")
    while True:
        try:
            prompt = input("你 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("")
            return 0
        if not prompt:
            continue
        if prompt.lower() in {"exit", "quit", ":q", "退出"}:
            return 0
        try:
            result = agent.run(
                prompt,
                prefer=args.chat_prefer or args.prefer,
                allow_tools=not args.no_tools,
            )
        except FreeQuotaError as exc:
            print(f"[!] {exc}\n")
            continue
        print("Agent > " + result.get("answer", ""))
        meta = [f"来源 {result.get('source', '')}"]
        if result.get("model"):
            meta.append(f"模型 {result['model']}")
        if result.get("tokens"):
            meta.append(f"tokens {result['tokens']}")
        print("[" + " · ".join(meta) + "]\n")


def _cmd_chat(agent, args) -> int:
    if not args.prompt:
        return _chat_interactive(agent, args)
    prompt = " ".join(args.prompt)
    result = agent.run(
        prompt,
        prefer=args.chat_prefer or args.prefer,
        allow_tools=not args.no_tools,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.steps:
        for index, step in enumerate(result.get("steps", []), start=1):
            head = step.get("provider") or step.get("name") or "step"
            print(f"[{index}] {step.get('type')} · {head} · ok={step.get('ok')}")
            if step.get("result"):
                print(f"    {str(step['result'])[:400]}")
        print("-" * 48)
    print(result.get("answer", ""))
    meta = [f"来源 {result.get('source', '')}"]
    if result.get("model"):
        meta.append(f"模型 {result['model']}")
    if result.get("tokens"):
        meta.append(f"tokens {result['tokens']}")
    print("\n[" + " · ".join(meta) + "]")
    return 0


def _cmd_providers(agent, args) -> int:
    configs = agent.config.providers
    if args.json:
        payload = [configs[spec.name].spec and agent.router.providers[spec.name].describe() for spec in SPECS]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    rows = []
    for spec in sorted(SPECS, key=lambda s: (s.kind, s.priority)):
        provider = agent.router.providers.get(spec.name)
        ready = provider.is_ready() if provider else False
        rows.append(
            [
                spec.name,
                spec.label,
                provider.model if provider else spec.model,
                "可用" if ready else "未配置",
                "-" if spec.daily_limit is None else str(spec.daily_limit),
                "-" if spec.rpm is None else str(spec.rpm),
                spec.env_key or "（无需 Key）",
            ]
        )
    print(_table(["平台", "名称", "模型", "状态", "日请求上限", "每分钟上限", "环境变量"], rows))
    print("")
    for spec in sorted(SPECS, key=lambda s: (s.kind, s.priority)):
        print(f"* {spec.label}：{spec.free_notes}")
    return 0


def _cmd_quota(agent, args) -> int:
    limits = {name: cfg.spec.daily_limit for name, cfg in agent.config.providers.items()}
    rows = agent.quota.report(limits)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print("今天还没有调用记录。")
        return 0
    table_rows = []
    for row in rows:
        remaining = "-" if row["remaining"] is None else str(row["remaining"])
        table_rows.append(
            [
                row["provider"],
                str(row["requests"]),
                remaining,
                str(row["failures"]),
                str(row["tokens"]),
                row["last_used"] or "-",
            ]
        )
    print(_table(["平台", "今日请求", "剩余", "失败", "tokens", "最后使用"], table_rows))
    return 0


def _cmd_doctor(agent, args) -> int:
    rows = []
    for spec in sorted(SPECS, key=lambda s: (s.kind, s.priority)):
        provider = agent.router.providers.get(spec.name)
        ready = provider.is_ready() if provider else False
        hint = ""
        if not ready:
            if spec.env_key:
                hint = f"设置 {spec.env_key}"
            elif spec.needs_account_id:
                hint = "设置 CLOUDFLARE_ACCOUNT_ID"
            else:
                hint = "需要本地服务"
        rows.append([spec.name, "就绪" if ready else "未就绪", hint or "-", spec.signup_url])
    print(_table(["平台", "状态", "处理建议", "申请地址"], rows))
    ready_count = sum(1 for row in rows if row[1] == "就绪")
    print(f"\n已就绪平台：{ready_count} / {len(rows)}")
    if ready_count == 0:
        print("提示：复制 .env.example 为 .env，填入任意一个平台的 API Key 即可开始。")
    return 0


def _clean(value: str) -> str:
    """Strip a possible BOM (piped/redirected input) and surrounding spaces."""

    return value.replace("\ufeff", "").strip()


def _mask(value: str) -> str:
    if len(value) <= 8:
        return "*" * len(value)
    return value[:4] + "*" * (len(value) - 8) + value[-4:]


def _cmd_config(agent, args) -> int:
    """Interactive helper to store platform keys in the global .env."""

    from .config import save_dotenv
    from .providers.specs import SPECS

    env_path = agent.config.home / ".env"
    keyed = [spec for spec in SPECS if spec.env_key]

    if args.show:
        rows = []
        for spec in keyed:
            cfg = agent.config.providers[spec.name]
            if cfg.api_key:
                rows.append([spec.label, spec.env_key, _mask(cfg.api_key), cfg.model])
        if rows:
            print(_table(["平台", "环境变量", "Key", "模型"], rows))
        else:
            print("还没有配置任何 Key。运行 fqa config 交互式添加。")
        print(f"\n配置文件：{env_path}")
        return 0

    if args.clear:
        updates = {}
        for spec in keyed:
            if agent.config.providers[spec.name].api_key:
                updates[spec.env_key] = ""
        if not updates:
            print("没有需要清除的 Key。")
            return 0
        save_dotenv(env_path, updates)
        print(f"已清除 {len(updates)} 个 Key：{env_path}")
        return 0

    print("选择要添加 Key 的平台（可以连续添加多个，输入空行结束）：")
    for index, spec in enumerate(keyed, start=1):
        print(f"  {index:2d}. {spec.label:<26} {spec.env_key}")
    print()

    updates: dict[str, str] = {}
    while True:
        try:
            choice = _clean(input("平台序号（回车结束）："))
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not choice:
            break
        try:
            index = int(choice)
        except ValueError:
            print("请输入列表里的数字。")
            continue
        if not 1 <= index <= len(keyed):
            print("序号超出范围。")
            continue
        spec = keyed[index - 1]
        try:
            key = _clean(input(f"{spec.env_key}（回车跳过）："))
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if key:
            updates[spec.env_key] = key
            print(f"  已记录 {spec.env_key}")

    if not updates:
        print("没有新增任何 Key。")
        return 0
    save_dotenv(env_path, updates)
    print(f"\n已保存到 {env_path}")
    print("之后在任何目录运行 fqa chat \"你的问题\" 都会自动使用这些 Key。")
    return 0


def _cmd_tool(agent, tool_name: str, args: dict[str, Any]) -> int:
    result = agent.tools.run(tool_name, args)
    if not result.ok:
        print(f"[{tool_name}] 失败：{result.error}", file=sys.stderr)
        return 1
    print(result.content)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0

    try:
        agent = create_agent(
            dotenv_path=Path(args.env_file) if args.env_file else None,
            home=Path(args.home) if args.home else None,
            prefer=args.prefer or "",
            order=args.order or "",
        )
    except FreeQuotaError as exc:
        print(f"配置错误：{exc}", file=sys.stderr)
        return 2

    try:
        if args.command == "chat":
            return _cmd_chat(agent, args)
        if args.command == "weather":
            return _cmd_tool(agent, "weather", {"location": args.location, "days": args.days})
        if args.command == "translate":
            return _cmd_tool(agent, "translate", {"text": args.text, "to": args.to})
        if args.command == "search":
            return _cmd_tool(agent, "search", {"query": args.query})
        if args.command == "image":
            return _cmd_tool(
                agent, "image", {"prompt": args.prompt, "width": args.width, "height": args.height}
            )
        if args.command == "providers":
            return _cmd_providers(agent, args)
        if args.command == "quota":
            return _cmd_quota(agent, args)
        if args.command == "config":
            return _cmd_config(agent, args)
        if args.command == "doctor":
            return _cmd_doctor(agent, args)
        if args.command == "reset":
            agent.quota.reset(args.provider)
            print("用量记录已清空。")
            return 0
    except FreeQuotaError as exc:
        print(f"执行失败：{exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130

    parser.print_help()
    return 0
