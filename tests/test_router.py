import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from freequota.config import ProviderConfig
from freequota.providers.base import Provider
from freequota.providers.specs import SPECS_BY_NAME
from freequota.quota import QuotaTracker
from freequota.router import CircuitBreaker, Router


class FakeProvider(Provider):
    capability = "llm"

    def chat(self, messages, **kwargs):  # pragma: no cover - routing only
        return None


def make_provider(name: str, priority: int, daily_limit=None, ready: bool = True) -> FakeProvider:
    spec = replace(
        SPECS_BY_NAME["groq"],
        name=name,
        label=name,
        priority=priority,
        daily_limit=daily_limit,
        env_key="TEST_KEY",
        base_url="https://example.invalid",
    )
    config = ProviderConfig(spec=spec, api_key="key" if ready else "", model="test-model")
    return FakeProvider(config)


class RouterTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.quota = QuotaTracker(Path(self._tmp.name) / "usage.json")
        self.breaker = CircuitBreaker(threshold=2, cooldown=60)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _router(self, providers, order: str = "") -> Router:
        return Router(
            {p.name: p for p in providers},
            self.quota,
            breaker=self.breaker,
            order=order,
        )

    def test_orders_by_priority(self) -> None:
        router = self._router(
            [make_provider("slow", 80, daily_limit=10), make_provider("fast", 10, daily_limit=10)]
        )
        plan = router.plan("llm")
        self.assertEqual([p.provider.name for p in plan], ["fast", "slow"])

    def test_skips_exhausted_provider(self) -> None:
        router = self._router(
            [make_provider("done", 10, daily_limit=1), make_provider("other", 20, daily_limit=10)]
        )
        self.quota.record("done")
        plan = router.plan("llm")
        self.assertEqual([p.provider.name for p in plan], ["other"])

    def test_skips_unready_provider(self) -> None:
        router = self._router(
            [make_provider("nokey", 10, daily_limit=10, ready=False)]
        )
        self.assertEqual(router.plan("llm"), [])

    def test_preferred_provider_goes_first(self) -> None:
        router = self._router(
            [make_provider("a", 10, daily_limit=10), make_provider("b", 20, daily_limit=10)]
        )
        plan = router.plan("llm", prefer="b")
        self.assertEqual(plan[0].provider.name, "b")

    def test_circuit_breaker_opens_after_failures(self) -> None:
        router = self._router(
            [make_provider("flaky", 10, daily_limit=10), make_provider("ok", 20, daily_limit=10)]
        )
        router.note_failure("flaky")
        router.note_failure("flaky")
        plan = router.plan("llm")
        self.assertNotIn("flaky", [p.provider.name for p in plan])

    def test_success_resets_breaker(self) -> None:
        router = self._router([make_provider("flaky", 10, daily_limit=10)])
        router.note_failure("flaky")
        router.note_success("flaky")
        self.assertEqual(len(router.plan("llm")), 1)

    def test_explicit_order_overrides_built_in_priority(self) -> None:
        router = self._router(
            [
                make_provider("slow", 80, daily_limit=10),
                make_provider("fast", 10, daily_limit=10),
            ],
            order="slow,fast",
        )
        plan = router.plan("llm")
        self.assertEqual([p.provider.name for p in plan], ["slow", "fast"])
        self.assertIn("指定顺序", plan[0].reason)

    def test_order_can_be_given_per_call_environment(self) -> None:
        router = self._router(
            [make_provider("a", 10, daily_limit=10), make_provider("b", 20, daily_limit=10)],
            order="b",
        )
        plan = router.plan("llm")
        self.assertEqual(plan[0].provider.name, "b")

    def test_skipped_list_mentions_reason(self) -> None:
        router = self._router([make_provider("done", 10, daily_limit=1)])
        self.quota.record("done")
        skipped = dict(router.skipped("llm"))
        self.assertIn("done", skipped)


if __name__ == "__main__":
    unittest.main()
