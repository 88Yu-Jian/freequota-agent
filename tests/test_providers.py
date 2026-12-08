import unittest
from dataclasses import replace

from freequota.config import ProviderConfig
from freequota.providers.llm import PollinationsTextProvider
from freequota.providers.registry import build_provider
from freequota.providers.specs import SPECS_BY_NAME


class PollinationsTextProviderTests(unittest.TestCase):
    def provider(self) -> PollinationsTextProvider:
        spec = replace(
            SPECS_BY_NAME["pollinations_text"],
            name="pollinations_text",
            label="pollinations_text",
        )
        return PollinationsTextProvider(ProviderConfig(spec=spec, model="default"))

    def test_prompt_uses_only_the_last_user_message(self) -> None:
        prompt = self.provider().build_prompt(
            [
                {"role": "system", "content": "你是助手"},
                {"role": "user", "content": "第一个问题"},
                {"role": "assistant", "content": "回答"},
                {"role": "user", "content": "第二个问题"},
            ]
        )
        self.assertEqual(prompt, "第二个问题")
        self.assertNotIn("你是助手", prompt)

    def test_prompt_falls_back_to_last_message(self) -> None:
        prompt = self.provider().build_prompt([{"role": "assistant", "content": "只有回答"}])
        self.assertEqual(prompt, "只有回答")

    def test_url_is_encoded(self) -> None:
        url = self.provider().build_url("a b?c&d")
        self.assertTrue(url.startswith("https://text.pollinations.ai/"))
        self.assertNotIn(" ", url)
        self.assertNotIn("?", url)

    def test_long_prompt_is_truncated(self) -> None:
        provider = self.provider()
        url = provider.build_url("x" * 5000)
        self.assertLess(len(url), 2200)

    def test_rate_limit_is_retried_after_waiting(self) -> None:
        import freequota.providers.llm as llm_module

        calls = []

        def fake_request(url, **kwargs):
            calls.append(url)
            if len(calls) == 1:
                raise llm_module.http.HttpError(
                    "HTTP 402", 402, "Free limit reached: Please wait 1 seconds"
                )
            return llm_module.http.Response(status=200, body="答案是 42")

        original = llm_module.http.request
        llm_module.http.request = fake_request
        try:
            result = self.provider().chat([{"role": "user", "content": "问题"}])
        finally:
            llm_module.http.request = original

        self.assertEqual(result.text, "答案是 42")
        self.assertEqual(len(calls), 2)

    def test_registry_builds_the_keyless_provider(self) -> None:
        spec = SPECS_BY_NAME["pollinations_text"]
        provider = build_provider(ProviderConfig(spec=spec, model="default"))
        self.assertIsInstance(provider, PollinationsTextProvider)
        self.assertEqual(provider.capability, "llm")
        self.assertTrue(provider.is_ready())


if __name__ == "__main__":
    unittest.main()
