"""LLM providers.

Most platforms speak the OpenAI chat-completions dialect, so they share one
implementation; Gemini, Cloudflare Workers AI and Hugging Face need small
native adapters.
"""

from __future__ import annotations

import re
import time
import urllib.parse
from typing import Any, Sequence

from .. import http
from ..errors import ProviderError
from .base import ChatResult, Message, Provider


class OpenAICompatibleProvider(Provider):
    """Any endpoint that accepts POST /chat/completions."""

    capability = "llm"

    def endpoint(self) -> str:
        return self.config.base_url.rstrip("/") + self.spec.path

    def headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        headers.update(self.spec.headers)
        return headers

    def chat(
        self,
        messages: Sequence[Message],
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout: int = 60,
        **_: Any,
    ) -> ChatResult:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [dict(m) for m in messages],
            "stream": False,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        started = time.time()
        response = http.request(
            self.endpoint(),
            method="POST",
            headers=self.headers(),
            payload=payload,
            timeout=timeout,
        )
        data = response.json()
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(
                f"unexpected response from {self.name}: {str(data)[:200]}",
                provider=self.name,
            ) from exc
        usage = data.get("usage") or {}
        tokens = int(usage.get("total_tokens") or usage.get("completion_tokens") or 0)
        return ChatResult(
            text=text,
            provider=self.name,
            model=str(payload["model"]),
            tokens=tokens,
            latency_ms=int((time.time() - started) * 1000),
            raw=data,
        )


WAIT_HINT = re.compile(r"(?:wait|等待)\s*(\d+)\s*(?:seconds?|秒)", re.I)


def _wait_seconds(text: str) -> int:
    """Pull the retry delay out of a rate-limit message."""

    match = WAIT_HINT.search(text or "")
    if not match:
        return 0
    try:
        return int(match.group(1))
    except ValueError:
        return 0


class PollinationsTextProvider(Provider):
    """Keyless text completion through Pollinations (plain GET endpoint)."""

    capability = "llm"
    max_prompt_chars = 700

    def build_prompt(self, messages: Sequence[Message]) -> str:
        """只取最后一条用户消息。

        这个通道用 GET 把 prompt 放进 URL，长度受限；把系统提示词一起带上
        会让 URL 超长并返回 404，所以这里只发用户问题。
        """

        for message in reversed(list(messages)):
            if message.get("role") == "user":
                return message.get("content", "")
        return messages[-1].get("content", "") if messages else ""

    def build_url(self, prompt: str) -> str:
        trimmed = prompt[: self.max_prompt_chars]
        base = self.config.base_url.rstrip("/")
        return f"{base}/{urllib.parse.quote(trimmed, safe='')}"

    def chat(
        self,
        messages: Sequence[Message],
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout: int = 60,
        **_: Any,
    ) -> ChatResult:
        url = self.build_url(self.build_prompt(messages))
        started = time.time()
        response = None
        for attempt in range(2):
            try:
                response = http.request(url, timeout=timeout)
                break
            except http.HttpError as exc:
                detail = f"{exc.body} {exc}"
                wait = _wait_seconds(detail)
                if attempt == 0 and 0 < wait <= 60:
                    # 免 Key 通道限流（每 IP 每 45 秒 1 条）：等它说的时长再试一次
                    time.sleep(wait + 1)
                    continue
                if attempt == 0 and exc.status in (403, 404):
                    # 换个模型参数再试一次
                    url = url + ("&" if "?" in url else "?") + "model=openai"
                    continue
                raise
        if response is None:
            raise http.HttpError("免 Key 文本通道无响应", 502)
        text = response.body.strip()
        if not text:
            raise ProviderError(
                f"empty response from {self.name}", provider=self.name
            )
        return ChatResult(
            text=text,
            provider=self.name,
            model=self.model,
            latency_ms=int((time.time() - started) * 1000),
            raw={"url": url},
        )


class GeminiProvider(Provider):
    """Google Gemini native generateContent endpoint."""

    capability = "llm"

    def endpoint(self) -> str:
        return f"{self.config.base_url.rstrip('/')}/{self.model}:generateContent"

    def chat(
        self,
        messages: Sequence[Message],
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout: int = 60,
        **_: Any,
    ) -> ChatResult:
        system_parts = [m["content"] for m in messages if m.get("role") == "system"]
        contents = [
            {
                "role": "model" if m.get("role") == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
            if m.get("role") != "system"
        ]
        payload: dict[str, Any] = {"contents": contents}
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n".join(system_parts)}]}
        generation: dict[str, Any] = {}
        if temperature is not None:
            generation["temperature"] = temperature
        if max_tokens is not None:
            generation["maxOutputTokens"] = max_tokens
        if generation:
            payload["generationConfig"] = generation

        started = time.time()
        response = http.request(
            self.endpoint(),
            method="POST",
            headers={
                "x-goog-api-key": self.config.api_key,
                "Content-Type": "application/json",
            },
            payload=payload,
            timeout=timeout,
        )
        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise ProviderError(
                f"unexpected response from {self.name}: {str(data)[:200]}", provider=self.name
            )
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts)
        tokens = int((data.get("usageMetadata") or {}).get("totalTokenCount") or 0)
        return ChatResult(
            text=text,
            provider=self.name,
            model=self.model,
            tokens=tokens,
            latency_ms=int((time.time() - started) * 1000),
            raw=data,
        )


class CloudflareProvider(Provider):
    """Cloudflare Workers AI run endpoint."""

    capability = "llm"

    def endpoint(self) -> str:
        account = self.config.account_id
        return (
            f"https://api.cloudflare.com/client/v4/accounts/{account}"
            f"/ai/run/{self.model}"
        )

    def chat(
        self,
        messages: Sequence[Message],
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout: int = 60,
        **_: Any,
    ) -> ChatResult:
        payload: dict[str, Any] = {"messages": [dict(m) for m in messages]}
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        started = time.time()
        response = http.request(
            self.endpoint(),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
            payload=payload,
            timeout=timeout,
        )
        data = response.json()
        if not data.get("success", True):
            raise ProviderError(
                f"cloudflare error: {str(data.get('errors'))[:200]}", provider=self.name
            )
        result = data.get("result") or {}
        text = result.get("response") or result.get("response_text") or ""
        return ChatResult(
            text=text,
            provider=self.name,
            model=self.model,
            latency_ms=int((time.time() - started) * 1000),
            raw=data,
        )


class HuggingFaceProvider(Provider):
    """Hugging Face serverless inference endpoint."""

    capability = "llm"

    def endpoint(self) -> str:
        return f"{self.config.base_url.rstrip('/')}/{self.model}"

    def chat(
        self,
        messages: Sequence[Message],
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout: int = 60,
        **_: Any,
    ) -> ChatResult:
        prompt = "\n".join(f"{m.get('role', 'user')}: {m['content']}" for m in messages)
        parameters: dict[str, Any] = {}
        if temperature is not None:
            parameters["temperature"] = temperature
        if max_tokens is not None:
            parameters["max_new_tokens"] = max_tokens

        started = time.time()
        response = http.request(
            self.endpoint(),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
            payload={"inputs": prompt, "parameters": parameters},
            timeout=timeout,
        )
        data = response.json()
        text = ""
        if isinstance(data, list) and data:
            first = data[0]
            if isinstance(first, dict):
                text = first.get("generated_text") or ""
        elif isinstance(data, dict):
            text = data.get("generated_text") or data.get("error") or ""
        if not text:
            raise ProviderError(
                f"unexpected response from {self.name}: {str(data)[:200]}", provider=self.name
            )
        return ChatResult(
            text=text,
            provider=self.name,
            model=self.model,
            latency_ms=int((time.time() - started) * 1000),
            raw=data if isinstance(data, dict) else {"result": data},
        )
