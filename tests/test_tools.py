import unittest

from freequota.tools.builtin import BUILTIN_TOOLS
from freequota.tools.registry import ToolRegistry


class ToolRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = ToolRegistry(BUILTIN_TOOLS)

    def test_weather_intent(self) -> None:
        matched = self.registry.match("北京今天天气怎么样")
        self.assertIsNotNone(matched)
        tool, args = matched
        self.assertEqual(tool.name, "weather")
        self.assertIn("北京", args["location"])

    def test_weather_intent_after_keyword(self) -> None:
        matched = self.registry.match("天气 上海")
        self.assertIsNotNone(matched)
        tool, args = matched
        self.assertEqual(tool.name, "weather")
        self.assertIn("上海", args["location"])

    def test_translate_intent(self) -> None:
        matched = self.registry.match("翻译成英文 hello world")
        self.assertIsNotNone(matched)
        tool, args = matched
        self.assertEqual(tool.name, "translate")
        self.assertEqual(args["to"], "en")
        self.assertIn("hello world", args["text"])

    def test_search_intent(self) -> None:
        matched = self.registry.match("搜索 量子计算")
        self.assertIsNotNone(matched)
        tool, args = matched
        self.assertEqual(tool.name, "search")
        self.assertIn("量子计算", args["query"])

    def test_image_intent(self) -> None:
        matched = self.registry.match("画一只戴帽子的柴犬")
        self.assertIsNotNone(matched)
        tool, args = matched
        self.assertEqual(tool.name, "image")
        self.assertIn("柴犬", args["prompt"])

    def test_calc_tool_evaluates(self) -> None:
        result = self.registry.run("calc", {"expression": "3 * (4 + 5)"})
        self.assertTrue(result.ok)
        self.assertEqual(result.content, "27")

    def test_calc_tool_rejects_unsafe(self) -> None:
        result = self.registry.run("calc", {"expression": "__import__('os').system('x')"})
        self.assertFalse(result.ok)

    def test_unknown_tool_is_reported(self) -> None:
        result = self.registry.run("nope", {})
        self.assertFalse(result.ok)

    def test_describe_lists_all_tools(self) -> None:
        names = {item["name"] for item in self.registry.describe()}
        self.assertTrue({"weather", "translate", "search", "image", "time", "calc"} <= names)


if __name__ == "__main__":
    unittest.main()
