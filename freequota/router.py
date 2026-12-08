"""Choosing which free platform should serve a request.

Routing rules, in order of importance:

1. the provider must be configured (key present, not disabled);
2. the provider must still have free quota left today;
3. the provider must not be in an open circuit-breaker window;
4. otherwise the provider with the best priority and the most remaining
   quota wins, and the caller's preferred provider is tried first.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Iterable

from .providers.base import Provider
from .quota import QuotaTracker


class CircuitBreaker:
    """Skips a provider that just failed several times in a row."""

    def __init__(self, threshold: int = 3, cooldown: int = 120) -> None:
        self.threshold = threshold
        self.cooldown = cooldown
        self._failures: dict[str, int] = {}
        self._opened_at: dict[str, float] = {}

    def record_failure(self, provider: str) -> None:
        self._failures[provider] = self._failures.get(provider, 0) + 1
        if self._failures[provider] >= self.threshold:
            self._opened_at[provider] = time.time()

    def record_success(self, provider: str) -> None:
        self._failures.pop(provider, None)
        self._opened_at.pop(provider, None)

    def is_open(self, provider: str) -> bool:
        opened = self._opened_at.get(provider)
        if opened is None:
            return False
        if time.time() - opened > self.cooldown:
            self._opened_at.pop(provider, None)
            self._failures.pop(provider, None)
            return False
        return True

    def failures(self, provider: str) -> int:
        return self._failures.get(provider, 0)


@dataclass
class RoutePlan:
    """One candidate provider plus the reason it was picked."""

    provider: Provider
    reason: str = ""
    score: float = 0.0


class Router:
    """Builds an ordered list of providers for a request."""

    def __init__(
        self,
        providers: dict[str, Provider],
        quota: QuotaTracker,
        breaker: CircuitBreaker | None = None,
        prefer: str = "",
        order: str = "",
    ) -> None:
        self.providers = providers
        self.quota = quota
        self.breaker = breaker or CircuitBreaker()
        self.prefer = prefer
        self.order = [name.strip() for name in str(order or "").split(",") if name.strip()]
        # 本次会话里连不上的平台（例如没装 Ollama），之后直接跳过
        self.unreachable: set[str] = set()

    def effective_priority(self, provider: Provider) -> int:
        """Lower value means "try me first".

        An explicit order (FREEQUOTA_ORDER / --order) always wins over the
        built-in priority, so configuring many platforms does not force you to
        accept the default sequence.
        """

        if provider.name in self.order:
            return self.order.index(provider.name)
        return 1000 + provider.spec.priority

    def ready(self, capability: str = "llm") -> list[Provider]:
        return [
            provider
            for provider in self.providers.values()
            if provider.capability == capability and provider.is_ready()
        ]

    def plan(
        self,
        capability: str = "llm",
        prefer: str | None = None,
        exclude: Iterable[str] = (),
    ) -> list[RoutePlan]:
        prefer = (prefer or self.prefer or "").strip()
        excluded = set(exclude)
        plans: list[RoutePlan] = []
        for provider in self.ready(capability):
            if provider.name in excluded:
                continue
            if provider.name in self.unreachable:
                continue
            spec = provider.spec
            limit = spec.daily_limit
            if limit is not None and self.quota.is_exhausted(provider.name, limit):
                continue
            if self.breaker.is_open(provider.name):
                continue
            remaining = self.quota.remaining(provider.name, limit)
            priority = self.effective_priority(provider)
            score = 1000.0 - float(priority)
            if remaining is not None:
                score += min(float(remaining), 200.0) * 2.0
            score -= self.breaker.failures(provider.name) * 25.0
            if provider.name in self.order:
                reason = f"指定顺序第 {self.order.index(provider.name) + 1} 位"
            else:
                reason = f"优先级 {spec.priority}"
            if remaining is not None:
                reason += f"，今日剩余 {remaining}/{limit}"
            plans.append(RoutePlan(provider=provider, reason=reason, score=score))
        plans.sort(
            key=lambda plan: (
                0 if prefer and plan.provider.name == prefer else 1,
                -plan.score,
                self.effective_priority(plan.provider),
            )
        )
        return plans

    def skipped(self, capability: str = "llm") -> list[tuple[str, str]]:
        """Providers that are configured but currently unusable."""

        result: list[tuple[str, str]] = []
        for provider in self.providers.values():
            if provider.capability != capability:
                continue
            if not provider.is_ready():
                continue
            limit = provider.spec.daily_limit
            if limit is not None and self.quota.is_exhausted(provider.name, limit):
                result.append((provider.name, f"今日额度已用完 ({limit} 次)"))
            elif self.breaker.is_open(provider.name):
                result.append((provider.name, "连续失败，暂时熔断"))
        return result

    def note_success(self, provider: str) -> None:
        self.breaker.record_success(provider)

    def note_failure(self, provider: str) -> None:
        self.breaker.record_failure(provider)

    def note_unreachable(self, provider: str) -> None:
        """Mark a platform as unreachable for the rest of this session."""

        self.unreachable.add(provider)
