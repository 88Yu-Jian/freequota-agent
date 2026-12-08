import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from freequota.agent import Agent
from freequota.config import Config, ProviderConfig
from freequota.providers.base import ChatResult, Provider
from freequota.providers.specs import SPECS_BY_NAME
from freequota.quota import QuotaTracker
from freequota.router import CircuitBreaker, Router
from freequota.tools.builtin import BUILTIN_TOOLS
from freequota.tools.registry import ToolRegistry


class EchoProvider(Provider):
    capability = "llm"

    def chat(self, messages, **kwargs):
        return ChatResult(text="回答：ok", provider=self.name, model="test", tokens=7)


class DirectiveProvider(Provider):
    """Answers once with a tool directive, then with a final answer."""

    capability = "llm"

    def __init__(self, config):
        super().__init__(config)
        self.calls = 0

    def chat(self, messages, **kwargs):
        self.calls += 1
        if self.calls == 1:
            return ChatResult(
                text='[[tool:calc {"expression": "6*7"}]]',
                provider=self.name,
                model="test",
            )
        return ChatResult(text="最终答案 42", provider=self.name, model="test")


class AgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        home = Path(self._tmp.name)
        self.config = Config.load(dotenv_path=home / "no-such.env", home=home)
        self.quota = QuotaTracker(home / "usage.json")
        spec = replace(
            SPECS_BY_NAME["groq"],
            name="echo",
            label="echo",
            env_key="TEST_KEY",
            daily_limit=10,
        )
        provider = EchoProvider(ProviderConfig(spec=spec, api_key="k", model="m"))
        self.router = Router({"echo": provider}, self.quota, breaker=CircuitBreaker())
        self.agent = Agent(self.config, self.quota, self.router, ToolRegistry(BUILTIN_TOOLS))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_system_prompt_lists_the_tools(self) -> None:
        prompt = self.agent.system_prompt()
        self.assertIn("weather", prompt)
        self.assertIn("search", prompt)
        self.assertIn("calc", prompt)

    def test_llm_answer_is_returned_and_recorded(self) -> None:
        result = self.agent.run("介绍一下量子计算", allow_tools=False)
        self.assertEqual(result["answer"], "回答：ok")
        self.assertEqual(result["source"], "llm:echo")
        self.assertEqual(self.quota.used_today("echo"), 1)

    def test_model_can_call_a_tool_and_continue(self) -> None:
        spec = replace(
            SPECS_BY_NAME["groq"],
            name="echo",
            label="echo",
            env_key="TEST_KEY",
            daily_limit=10,
        )
        provider = DirectiveProvider(ProviderConfig(spec=spec, api_key="k", model="m"))
        router = Router({"echo": provider}, self.quota, breaker=CircuitBreaker())
        agent = Agent(self.config, self.quota, router, ToolRegistry(BUILTIN_TOOLS))
        result = agent.run("帮我算个东西", allow_tools=True)
        self.assertEqual(result["answer"], "最终答案 42")
        self.assertEqual(provider.calls, 2)
        tool_steps = [s for s in result["steps"] if s["type"] == "tool"]
        self.assertEqual(len(tool_steps), 1)
        self.assertIn("42", tool_steps[0]["result"])


if __name__ == "__main__":
    unittest.main()
