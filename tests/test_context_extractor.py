import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from llm import Generation
from methods import level1, level2
from symbolic.context_extractor import extract_context

ROOT = Path(__file__).resolve().parents[1]


def trace(line, filename="candidate.py"):
    return f'Traceback (most recent call last):\n  File "{filename}", line {line}, in f\nTypeError: failed\n'


class ContextTests(unittest.TestCase):
    def test_real_benchmark(self):
        source = (ROOT / "benchmark/sklearn_001/source.py").read_text()
        result = extract_context(source, trace(5))
        self.assertEqual(result["status"], "unique")
        call = result["candidates"][0]
        self.assertEqual(call["function"], "OneHotEncoder")
        self.assertEqual(call["keyword_arguments"], [{"name": "sparse", "value": "False"}])
        self.assertEqual(call["assignment"], "encoder = OneHotEncoder(sparse=False)")
        self.assertEqual(result["imports"][0]["names"][0]["name"], "OneHotEncoder")
        json.dumps(result)

    def test_multiple_nested_and_same_line_are_ambiguous(self):
        for source in ("x = outer(inner(1))\n", "a = first(); b = second()\n"):
            with self.subTest(source=source):
                context = extract_context(source, trace(1))
                self.assertEqual(context["status"], "ambiguous")
                self.assertEqual(len(context["candidates"]), 2)

    def test_multiline_and_arguments(self):
        source = "import numpy as np\nx = np.f(\n  1,\n  key=2,\n  **kwargs\n)\n"
        result = extract_context(source, trace(4))
        call = result["candidates"][0]
        self.assertEqual(result["status"], "unique")
        self.assertEqual(call["positional_arguments"], ["1"])
        self.assertEqual(call["keyword_arguments"], [{"name": "key", "value": "2"}, {"name": None, "value": "kwargs"}])
        self.assertEqual(result["imports"][0]["names"][0]["alias"], "np")

    def test_missing_invalid_or_no_call(self):
        self.assertEqual(extract_context("x = 1", trace(1, "other.py"))["status"], "missing_source_frame")
        self.assertEqual(extract_context("x = 1", trace(9))["status"], "invalid_line")
        self.assertEqual(extract_context("x = 1", trace(1))["status"], "no_call_on_line")
        self.assertEqual(extract_context("x = (", trace(1))["status"], "invalid_source")

    def test_innermost_matching_frame(self):
        tb = trace(1) + '  File "library.py", line 20, in g\n' + '  File "candidate.py", line 2, in h\n'
        self.assertEqual(extract_context('a()\nb()\n', tb)["candidates"][0]["function"], "b")

    def test_level2_augments_same_baseline_prompt(self):
        config = SimpleNamespace(model="test", host="local", temperature=0, seed=42, llm_timeout=1)
        response = Generation("x = 1", 1, 1, 0.1, {})
        with patch("methods.level1.generate", return_value=response):
            baseline = level1.migrate("f()", trace(1), "lib", "1", "2", config)
            augmented = level2.migrate("f()", trace(1), "lib", "1", "2", config)
        self.assertTrue(augmented.prompt.startswith(baseline.prompt))
        self.assertEqual(augmented.method_info["symbolic_context"]["status"], "unique")
        self.assertNotIn("Deterministically extracted context", baseline.prompt)


if __name__ == "__main__":
    unittest.main()
