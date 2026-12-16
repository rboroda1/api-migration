from types import SimpleNamespace
import unittest
from unittest.mock import patch
from aggregate import summarize
from executor import Execution
from experiment import evaluate
from methods.level1 import MigrationResult
from metrics import changes


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.problem = {'id':'p', 'library':'lib', 'old_version':'1', 'target_version':'2',
                        'development_cases':[1], 'held_out_cases':[99],
                        'comparison':{'relative_tolerance':1e-7, 'absolute_tolerance':1e-9}}
        self.args = SimpleNamespace(max_attempts=3, old_image='old', target_image='new')
        self.reference = Execution(True, outputs=[1])
        self.broken = Execution(False, traceback='original error', failure='runtime_error')

    def test_retry_starts_original_and_held_out_once(self):
        seen = []
        def migrate(source, trace, lib, old, new, config, *, feedback):
            seen.append((source, trace, feedback))
            return MigrationResult('x = 2' if len(seen) == 1 else 'x = 1', 'prompt', 'raw',
                                   {'input_tokens':2,'output_tokens':3}, {})
        held = []
        def execute(image, source, cases):
            if cases == [99]:
                held.append((image, source))
                return Execution(True, outputs=[9])
            return Execution(True, outputs=[2 if source == 'x = 2' else 1])
        with patch.dict('experiment.METHODS', {'level1':migrate}):
            result = evaluate(self.problem, 'x = 0', self.args, 'level1', execute, self.reference, self.broken)
        self.assertEqual(result['llm_calls'], 2)
        self.assertEqual(result['retries'], 1)
        self.assertIn('behavioral_mismatch', seen[1][2])
        self.assertTrue(all(item[:2] == ('x = 0', 'original error') for item in seen))
        self.assertEqual(len(held), 2)
        self.assertTrue(result['held_out_success'])
        self.assertEqual(result['input_tokens'], 4)

    def test_exhaustion_and_no_held_out(self):
        def migrate(*a, **kw):
            return MigrationResult('bad syntax !', 'p', 'r', {'input_tokens':1,'output_tokens':1}, {})
        with patch.dict('experiment.METHODS', {'level1':migrate}):
            result = evaluate(self.problem, 'x = 0', self.args, 'level1', lambda *a: self.fail('execution called'), self.reference, self.broken)
        self.assertEqual(result['failure'], 'exhausted_retry_budget')
        self.assertEqual([a['failure'] for a in result['attempts']], ['syntax_error'] * 3)
        self.assertIsNone(result['held_out_success'])

    def test_metrics_and_aggregate(self):
        self.assertEqual(changes('x=1\n', 'x = 1\n')['normalized']['patch_size'], 0)
        records = [{'schema_version':2, 'method':'level1', 'overall_behavioral_success':True,
                    'held_out_success':True, 'llm_calls':1, 'total_seconds':2},
                   {'schema_version':2, 'method':'level1', 'overall_behavioral_success':False,
                    'held_out_success':None, 'llm_calls':3, 'total_seconds':4}]
        result = summarize(records)['level1']
        self.assertEqual((result['problems'],result['overall_behavioral_successes'],result['mean_seconds_all']), (2,1,3))


if __name__ == '__main__':
    unittest.main()

class DiscoveryTests(unittest.TestCase):
    def test_images_and_overrides(self):
        from experiment import resolve_images
        problem = {'library': 'numpy', 'old_image': 'old:numpy', 'target_image': 'new:numpy'}
        self.assertEqual(resolve_images(problem), ('old:numpy', 'new:numpy'))
        self.assertEqual(resolve_images(problem, target_override='custom'), ('old:numpy', 'custom'))
        with self.assertRaises(ValueError):
            resolve_images({'library': 'pandas'})

    def test_suite_discovery_does_not_leak_final_into_development(self):
        import tempfile
        from pathlib import Path
        from experiment import discover_problems
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dev = root / 'benchmark' / 'sklearn_001'
            final = root / 'benchmark' / 'final' / 'numpy' / 'numpy_001'
            dev.mkdir(parents=True)
            final.mkdir(parents=True)
            (dev / 'problem.json').write_text('{}')
            (final / 'problem.json').write_text('{}')
            self.assertEqual(discover_problems(root, 'development'), [dev])
            self.assertEqual(discover_problems(root, 'final', 'numpy'), [final])
            self.assertEqual(discover_problems(root, 'final', 'pandas'), [])
