import tempfile
import unittest
from pathlib import Path

from freequota.quota import QuotaTracker


class QuotaTrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "usage.json"
        self.tracker = QuotaTracker(self.path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_records_a_request(self) -> None:
        self.tracker.record("groq", tokens=120)
        self.assertEqual(self.tracker.used_today("groq"), 1)
        self.assertEqual(self.tracker.usage("groq").tokens, 120)

    def test_remaining_and_exhaustion(self) -> None:
        for _ in range(3):
            self.tracker.record("groq")
        self.assertEqual(self.tracker.remaining("groq", 10), 7)
        self.assertFalse(self.tracker.is_exhausted("groq", 10))
        self.assertTrue(self.tracker.is_exhausted("groq", 3))

    def test_unknown_limit_has_no_remaining(self) -> None:
        self.tracker.record("ollama")
        self.assertIsNone(self.tracker.remaining("ollama", None))

    def test_persists_across_instances(self) -> None:
        self.tracker.record("gemini", tokens=10)
        reopened = QuotaTracker(self.path)
        self.assertEqual(reopened.used_today("gemini"), 1)

    def test_counts_failures(self) -> None:
        self.tracker.record("groq", ok=False)
        self.assertEqual(self.tracker.usage("groq").failures, 1)
        self.assertEqual(self.tracker.used_today("groq"), 1)

    def test_report_shape(self) -> None:
        self.tracker.record("groq")
        rows = self.tracker.report({"groq": 5})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["provider"], "groq")
        self.assertEqual(rows[0]["remaining"], 4)
        self.assertFalse(rows[0]["exhausted"])

    def test_reset(self) -> None:
        self.tracker.record("groq")
        self.tracker.reset("groq")
        self.assertEqual(self.tracker.used_today("groq"), 0)


if __name__ == "__main__":
    unittest.main()
