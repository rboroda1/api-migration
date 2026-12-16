import json
from pathlib import Path
import subprocess
import sys
import unittest
from verifier import equivalent

HARNESS = (Path(__file__).resolve().parents[1] / 'harnesses' / 'structured.py').read_text()


def run_source(body):
    proc = subprocess.run([sys.executable, '-c', HARNESS], input=json.dumps({'source': body, 'cases': [0]}),
                          text=True, capture_output=True, check=True)
    return json.loads(proc.stdout)


class StructuredHarnessTests(unittest.TestCase):
    def test_array_shape_and_dtype_are_preserved(self):
        a = run_source('import numpy as np\ndef solve(x): return np.array([[1, 2]], dtype="int32")')
        b = run_source('import numpy as np\ndef solve(x): return np.array([[1, 2]], dtype="int64")')
        self.assertTrue(a['ok'])
        self.assertFalse(equivalent(a['outputs'], b['outputs']))
        self.assertEqual(a['outputs'][0]['shape'], [1, 2])

    def test_dataframe_labels_and_dtypes_are_preserved(self):
        try:
            import pandas
        except ImportError:
            self.skipTest('pandas not installed')
        a = run_source('import pandas as pd\ndef solve(x): return pd.DataFrame({"a":[1,2]})')
        b = run_source('import pandas as pd\ndef solve(x): return pd.DataFrame({"b":[1,2]})')
        self.assertTrue(a['ok'])
        self.assertFalse(equivalent(a['outputs'], b['outputs']))

    def test_missing_values_are_tagged_and_unsupported_objects_fail(self):
        a = run_source('def solve(x): return [float("nan"), float("inf"), None]')
        self.assertTrue(a['ok'])
        self.assertEqual(a['outputs'][0]['values'][0]['value'], 'nan')
        self.assertFalse(run_source('def solve(x): return {1,2}')['ok'])


if __name__ == '__main__':
    unittest.main()
