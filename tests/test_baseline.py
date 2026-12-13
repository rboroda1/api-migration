import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from executor import Execution, run
from llm import Generation
from methods.level1 import migrate
from verifier import equivalent, verify

ROOT = Path(__file__).resolve().parents[1]


class BaselineTests(unittest.TestCase):
    def test_comparison(self):
        self.assertTrue(equivalent({"x": [[1.0, 2]]}, {"x": [[1.000000001, 2.0]]}))
        self.assertFalse(equivalent([1], [1, 2]))
        self.assertFalse(equivalent(True, 1))
        self.assertFalse(equivalent({"x": 1}, {"y": 1}))
        self.assertFalse(verify(Execution(False), Execution(True), {"relative_tolerance": 1e-7, "absolute_tolerance": 1e-9})["behavioral_success"])

    def test_prompt_and_fence(self):
        config = type("Config", (), dict(model="test", host="local", temperature=0, seed=42, llm_timeout=1))()
        with patch("methods.level1.generate", return_value=Generation("```python\nx = 1\n```", 3, 4, 0.1, {})) as generate:
            result = migrate("x = 0", "traceback", "lib", "1", "2", config)
        self.assertEqual(result.source, "x = 1\n")
        self.assertIn("traceback", generate.call_args.args[0])
        self.assertEqual(result.inference["input_tokens"], 3)

    def test_docker_unavailable(self):
        with patch("executor.subprocess.run", side_effect=FileNotFoundError):
            result = run("image", "source", [], "harness")
        self.assertEqual(result.failure, "docker_unavailable")

    def test_harness_contract(self):
        harness = (ROOT / "benchmark/sklearn_001/harness.py").read_text()
        payload = {"source": "def encode(data):\n import numpy as np\n return np.array(data)\n", "cases": [[[1], [2]]]}
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("NumPy is not installed on the host")
        proc = subprocess.run([sys.executable, "-c", harness], input=json.dumps(payload), text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(proc.stdout)["outputs"], [[[1], [2]]])


if __name__ == "__main__":
    unittest.main()
