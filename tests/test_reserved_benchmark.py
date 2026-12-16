import ast
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'benchmark' / 'evaluation'


class ReservedBenchmarkTests(unittest.TestCase):
    def test_reserved_suite_structure(self):
        ids = set()
        for library in ('numpy', 'pandas', 'sklearn'):
            problems = sorted((ROOT / library).glob('*/problem.json'))
            self.assertEqual(len(problems), 10, library)
            for path in problems:
                p = json.loads(path.read_text())
                self.assertEqual(path.parent.name, p['id'])
                self.assertNotIn(p['id'], ids)
                ids.add(p['id'])
                self.assertGreaterEqual(len(p['development_cases']), 2)
                self.assertGreaterEqual(len(p['held_out_cases']), 2)
                self.assertTrue(p['api_change_id'] and p['source_url'])
                for filename in ('source.py', 'reference.py', 'harness.py'):
                    ast.parse((path.parent / filename).read_text())
                self.assertNotEqual((path.parent / 'source.py').read_text(),
                                    (path.parent / 'reference.py').read_text())


if __name__ == '__main__':
    unittest.main()
