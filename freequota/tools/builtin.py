"""Built-in tools that use free, keyless APIs.

These run before any LLM is contacted, so a weather or translation request
costs zero tokens and works even without a single API key configured.
"""

from __future__ import annotations

import ast
import operator
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .. import http
from ..errors import ToolError
from .base import Tool, ToolResult

CJK = re.compile("[\u4e00-\u9fff]")

WMO = {
    0: "晴",
    1: "大部晴朗",
    2: "多云",
    3: "阴",
    45: "有雾",
    48: "雾凇",
    51: "小毛毛雨",
    53: "毛毛雨",
    55: "大毛毛雨",
    56: "冻毛毛雨",
    57: "强冻毛毛雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    66: "冻雨",
    67: "强冻雨",
    71: "小雪",
    73: "中雪",
    75: "大雪",
    77: "米雪",
    80: "阵雨",
    81: "强阵雨",
    82: "暴雨",
    85: "阵雪",
    86: "强阵雪",
    95: "雷阵雨",
    96: "雷阵雨伴冰雹",
    99: "强雷阵雨伴冰雹",
}


class WeatherTool(Tool):
    """Current and 3-day forecast via Open-Meteo (no API key)."""

    name = "weather"
    description = "查询某个城市/地区的当前天气与未来几天预报"
    args = ("location", "days")

    _AFTER = re.compile("(?:天气|weather|气温|温度)[\\s\\S]{0,4}?[:：]?\\s*(.+)?" )
    _BEFORE = re.compile("([\\u4e00-\\u9fffA-Za-z]{2,15})的?(?:今天|明天|未来)?天气")

    def match(self, text: str) -> dict[str, Any] | None:
        text = text.strip()
        before = self._BEFORE.search(text)
        if before:
            return {"location": before.group(1).strip(), "days": 3}
        after = self._AFTER.search(text)
        if after and after.group(1):
            return {"location": after.group(1).strip(), "days": 3}
        if after:
            return {"location": text, "days": 3}
        return None

    def run(self, args: dict[str, Any]) -> ToolResult:
        location = str(args.get("location") or "").strip()
        days = int(args.get("days") or 3)
        days = max(1, min(days, 7))
        if not location:
            return ToolResult(ok=False, content="", error="缺少城市名")

        geo = http.request(
            "https://geocoding-api.open-meteo.com/v1/search",
            query={"name": location, "count": 1, "language": "zh", "format": "json"},
            timeout=30,
        ).json()
        results = geo.get("results") or []
        if not results:
            return ToolResult(ok=False, content="", error=f"找不到地点：{location}")
        place = results[0]
        lat, lon = place["latitude"], place["longitude"]

        data = http.request(
            "https://api.open-meteo.com/v1/forecast",
            query={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
                "timezone": "auto",
                "forecast_days": days,
            },
            timeout=30,
        ).json()

        current = data.get("current") or {}
        code = int(current.get("weather_code") or 0)
        lines = [
            f"{place.get('name', location)}（{place.get('admin1', '')} {place.get('country', '')}）",
            f"当前：{WMO.get(code, '未知天气')}，{current.get('temperature_2m')}°C"
            f"（体感 {current.get('apparent_temperature')}°C），"
            f"湿度 {current.get('relative_humidity_2m')}%，风速 {current.get('wind_speed_10m')} km/h",
        ]
        daily = data.get("daily") or {}
        for index, day in enumerate(daily.get("time") or []):
            day_code = int((daily.get("weather_code") or [0])[index] or 0)
            lines.append(
                f"{day}：{WMO.get(day_code, '未知')}，"
                f"{daily.get('temperature_2m_min', [0])[index]}°C ~ "
                f"{daily.get('temperature_2m_max', [0])[index]}°C，"
                f"降水 {daily.get('precipitation_sum', [0])[index]} mm"
            )
        return ToolResult(ok=True, content="\n".join(lines), provider="open-meteo", data=data)


class TranslateTool(Tool):
    """Text translation via MyMemory (no API key)."""

    name = "translate"
    description = "把一段话翻译成中文或英文"
    args = ("text", "to")

    _LANG = "(英文|英语|中文|english|chinese|en|zh)"
    _PATTERN = re.compile("(?:翻译|translate)\\s*[:：]?\\s*(.+)", re.I)

    def match(self, text: str) -> dict[str, Any] | None:
        found = self._PATTERN.search(text.strip())
        if not found:
            return None
        payload = found.group(1).strip()
        if not payload:
            return None
        target = "en" if re.search("(英文|英语|english|\\ben\\b)", payload, re.I) else "zh"
        payload = re.sub(
            f"^(?:翻译)?(?:成|为|到)?\\s*{self._LANG}(?:\\b|\\s|$)", "", payload, flags=re.I
        )
        payload = re.sub(
            f"\\s*(?:翻译成|翻译为|译成|译为|into|to)\\s*{self._LANG}(?:\\b|\\s|$)",
            "",
            payload,
            flags=re.I,
        )
        payload = payload.strip(" :：,，。")
        if not payload:
            return None
        return {"text": payload, "to": target}

    def run(self, args: dict[str, Any]) -> ToolResult:
        text = str(args.get("text") or "").strip()
        target = str(args.get("to") or "zh").lower()
        if not text:
            return ToolResult(ok=False, content="", error="缺少待翻译内容")
        source = "zh" if CJK.search(text) else "en"
        if source == target:
            return ToolResult(ok=True, content=text, provider="mymemory")
        pair = f"{'zh-CN' if source == 'zh' else 'en'}|{'zh-CN' if target == 'zh' else 'en'}"
        data = http.request(
            "https://api.mymemory.translated.net/get",
            query={"q": text, "langpair": pair},
            timeout=30,
        ).json()
        translated = ((data.get("responseData") or {}).get("translatedText")) or ""
        if not translated:
            return ToolResult(ok=False, content="", error="翻译服务无返回")
        return ToolResult(
            ok=True,
            content=translated,
            provider="mymemory",
            data={"source": source, "target": target, "pair": pair},
        )


class SearchTool(Tool):
    """Web lookup via DuckDuckGo instant answers + Wikipedia summary."""

    name = "search"
    description = "搜索事实性资料并给出简短答案与来源"
    args = ("query",)

    _PATTERN = re.compile("(?:搜索|search|查一下|查询|百度一下)[\\s\\S]{0,4}?[:：]?\\s*(.+)")

    def match(self, text: str) -> dict[str, Any] | None:
        found = self._PATTERN.search(text.strip())
        if not found:
            return None
        query = found.group(1).strip()
        if not query:
            return None
        return {"query": query}

    def run(self, args: dict[str, Any]) -> ToolResult:
        query = str(args.get("query") or "").strip()
        if not query:
            return ToolResult(ok=False, content="", error="缺少搜索关键词")

        ddg = http.request(
            "https://api.duckduckgo.com/",
            query={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
            timeout=30,
        ).json()
        abstract = (ddg.get("AbstractText") or "").strip()
        related = [
            item.get("Text", "")
            for item in (ddg.get("RelatedTopics") or [])
            if isinstance(item, dict) and item.get("Text")
        ]
        source = "duckduckgo"
        if abstract:
            body = abstract
        else:
            wiki = self._wikipedia(query)
            if wiki:
                body = wiki
                source = "wikipedia"
            elif related:
                body = "\n".join(related[:3])
            else:
                return ToolResult(
                    ok=False,
                    content="",
                    error="没有找到直接答案，请换一种说法或使用 LLM 回答",
                )
        if related and abstract:
            body = body + "\n\n" + "\n".join(related[:3])
        return ToolResult(ok=True, content=body, provider=source, data={"query": query})

    @staticmethod
    def _wikipedia(query: str) -> str:
        try:
            found = http.request(
                "https://zh.wikipedia.org/w/api.php",
                query={
                    "action": "query",
                    "list": "search",
                    "srsearch": query,
                    "format": "json",
                    "utf8": 1,
                },
                timeout=30,
            ).json()
            hits = ((found.get("query") or {}).get("search")) or []
            if not hits:
                return ""
            title = hits[0].get("title", "")
            summary = http.request(
                f"https://zh.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}",
                timeout=30,
            ).json()
            return (summary.get("extract") or "").strip()
        except Exception:
            return ""


class ImageTool(Tool):
    """Text-to-image through Pollinations (no API key)."""

    name = "image"
    description = "根据描述生成一张图片并返回图片链接"
    args = ("prompt", "width", "height")

    _PATTERN = re.compile("(?:画|生成图|画图|做图|image|图片)[\\s\\S]{0,4}?[:：]?\\s*(.+)")

    def match(self, text: str) -> dict[str, Any] | None:
        found = self._PATTERN.search(text.strip())
        if not found:
            return None
        prompt = found.group(1).strip()
        if not prompt:
            return None
        return {"prompt": prompt}

    def run(self, args: dict[str, Any]) -> ToolResult:
        prompt = str(args.get("prompt") or "").strip()
        if not prompt:
            return ToolResult(ok=False, content="", error="缺少画面描述")
        width = int(args.get("width") or 1024)
        height = int(args.get("height") or 1024)
        from ..providers.media import PollinationsImageProvider
        from ..providers.specs import SPECS_BY_NAME

        spec = SPECS_BY_NAME["pollinations"]
        provider = PollinationsImageProvider(_image_config(spec))
        url = provider.generate(prompt, width=width, height=height)
        return ToolResult(
            ok=True,
            content=f"图片链接：{url}",
            provider="pollinations",
            data={"url": url, "prompt": prompt},
        )


def _image_config(spec) -> Any:
    from ..config import ProviderConfig

    return ProviderConfig(spec=spec, model=spec.model)


class TimeTool(Tool):
    """Local time in any IANA timezone."""

    name = "time"
    description = "查询指定时区的当前时间"
    args = ("timezone",)

    _PATTERN = re.compile("(?:时间|time)[\\s\\S]{0,6}?[:：]\\s*(.+)")

    def match(self, text: str) -> dict[str, Any] | None:
        found = self._PATTERN.search(text.strip())
        if not found:
            return None
        return {"timezone": found.group(1).strip()}

    def run(self, args: dict[str, Any]) -> ToolResult:
        tz_name = str(args.get("timezone") or "Asia/Shanghai").strip()
        try:
            from zoneinfo import ZoneInfo

            now = datetime.now(ZoneInfo(tz_name))
        except Exception:
            now = datetime.now(timezone.utc)
            tz_name = "UTC"
        return ToolResult(
            ok=True,
            content=f"{tz_name} 当前时间：{now.strftime('%Y-%m-%d %H:%M:%S %Z')}",
            provider="python",
        )


class CalcTool(Tool):
    """Safe arithmetic evaluation."""

    name = "calc"
    description = "计算数学表达式"
    args = ("expression",)

    _PATTERN = re.compile("(?:计算|calc)[\\s\\S]{0,4}?[:：]?\\s*(.+)")

    _OPS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def match(self, text: str) -> dict[str, Any] | None:
        found = self._PATTERN.search(text.strip())
        if not found:
            return None
        return {"expression": found.group(1).strip()}

    def run(self, args: dict[str, Any]) -> ToolResult:
        expression = str(args.get("expression") or "").strip()
        if not expression:
            return ToolResult(ok=False, content="", error="缺少表达式")
        try:
            tree = ast.parse(expression, mode="eval")
            value = self._eval(tree.body)
        except (SyntaxError, TypeError, ValueError, ZeroDivisionError) as exc:
            return ToolResult(ok=False, content="", error=f"无法计算：{exc}")
        return ToolResult(ok=True, content=str(value), provider="python")

    def _eval(self, node: ast.AST) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in self._OPS:
            return self._OPS[type(node.op)](self._eval(node.left), self._eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in self._OPS:
            return self._OPS[type(node.op)](self._eval(node.operand))
        raise ValueError("表达式中包含不支持的运算")


BUILTIN_TOOLS: tuple[Tool, ...] = (
    WeatherTool(),
    TranslateTool(),
    SearchTool(),
    ImageTool(),
    TimeTool(),
    CalcTool(),
)
