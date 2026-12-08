"""A very small HTTP client built on the standard library only.

The project deliberately has zero third-party dependencies, so every network
call goes through request(). It returns raw headers as well, because several
free tiers advertise their remaining allowance through rate-limit headers that
the quota tracker consumes.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Mapping

USER_AGENT = "freequota-agent/0.1.0 (+https://github.com/88Yu-Jian/freequota-agent)"


class HttpError(RuntimeError):
    """An HTTP request failed."""

    def __init__(
        self,
        message: str,
        status: int | None = None,
        body: str = "",
        connection_error: bool = False,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.body = body
        self.connection_error = connection_error

    @property
    def is_rate_limited(self) -> bool:
        return self.status == 429


@dataclass
class Response:
    """A minimal HTTP response."""

    status: int
    body: str
    headers: dict[str, str] = field(default_factory=dict)
    url: str = ""

    def json(self) -> Any:
        try:
            return json.loads(self.body)
        except json.JSONDecodeError as exc:
            raise HttpError(
                f"invalid JSON in response: {exc}", self.status, self.body[:400]
            ) from exc

    def header(self, name: str, default: str = "") -> str:
        return self.headers.get(name.lower(), default)


def request(
    url: str,
    *,
    method: str = "GET",
    headers: Mapping[str, str] | None = None,
    payload: Any | None = None,
    query: Mapping[str, Any] | None = None,
    timeout: int = 60,
    retries: int = 2,
    backoff: float = 1.6,
) -> Response:
    """Perform an HTTP request, retrying on 429 and 5xx responses."""

    if query:
        encoded = urllib.parse.urlencode(
            {k: v for k, v in query.items() if v is not None}, doseq=True
        )
        if encoded:
            url = f"{url}{'&' if '?' in url else '?'}{encoded}"

    body: bytes | None = None
    request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        request_headers.update({k: v for k, v in headers.items() if v})
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request_headers.setdefault("Content-Type", "application/json")

    last_error: HttpError | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            url, data=body, headers=request_headers, method=method.upper()
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
                return Response(
                    status=resp.status,
                    body=raw,
                    headers={k.lower(): v for k, v in resp.headers.items()},
                    url=resp.geturl(),
                )
        except urllib.error.HTTPError as exc:
            try:
                text = exc.read().decode("utf-8", "replace")
            except Exception:
                text = ""
            headers_lower = {k.lower(): v for k, v in (exc.headers or {}).items()}
            error = HttpError(f"HTTP {exc.code} for {url}: {text[:200]}", exc.code, text)
            if exc.code == 429 or exc.code >= 500:
                last_error = error
                if attempt < retries:
                    delay = _retry_after(headers_lower) or (backoff**attempt)
                    time.sleep(min(float(delay), 30))
                    continue
            raise error from exc
        except urllib.error.URLError as exc:
            last_error = HttpError(
                f"network error for {url}: {exc.reason}", connection_error=True
            )
            if attempt < retries:
                time.sleep(backoff**attempt)
                continue
            raise last_error from exc

    raise last_error or HttpError(f"request failed: {url}")


def _retry_after(headers: Mapping[str, str]) -> float:
    raw = headers.get("retry-after", "")
    try:
        return float(raw)
    except (TypeError, ValueError):
        return 0.0
