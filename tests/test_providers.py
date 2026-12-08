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

    def test_prompt_keeps_system_and_user_content(self) -> None:
        prompt = self.provider().build_prompt(
            [
                {"role": "system", "content": "你是助手"},
                {"role": "user", "content": "你好"},
            ]
        )
        self.assertIn("你是助手", prompt)
        self.assertIn("你好", prompt)

    def test_url_is_encoded(self) -> None:
        url = self.provider().build_url("a b?c&d")
        self.assertTrue(url.startswith("https://text.pollinations.ai/"))
        self.assertNotIn(" ", url)
        self.assertNotIn("?", url)

    def test_long_prompt_is_truncated(self) -> None:
        provider = self.provider()
        url = provider.build_url("x" * 5000)
        self.assertLess(len(url), 2200)

    def test_registry_builds_the_keyless_provider(self) -> None:
        spec = SPECS_BY_NAME["pollinations_text"]
        provider = build_provider(ProviderConfig(spec=spec, model="default"))
        self.assertIsInstance(provider, PollinationsTextProvider)
        self.assertEqual(provider.capability, "llm")
        self.assertTrue(provider.is_ready())


if __name__ == "__main__":
    unittest.main()
