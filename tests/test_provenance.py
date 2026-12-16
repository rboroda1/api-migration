import io
import unittest
from unittest.mock import patch
from provenance import digest_text, image_id, model_id
from aggregate import summarize


class ProvenanceTests(unittest.TestCase):
    def test_digest_stable_and_image_error_explicit(self):
        self.assertEqual(digest_text('abc'), digest_text('abc'))
        self.assertNotEqual(digest_text('abc'), digest_text('abd'))
        with patch('provenance.subprocess.run', side_effect=FileNotFoundError('docker')):
            self.assertIsNone(image_id('image')['id'])

    def test_model_digest_and_unavailable_service(self):
        response = io.BytesIO(b'{"models":[{"name":"m:latest","digest":"sha256:abc"}]}')
        with patch('provenance.urlopen', return_value=response):
            self.assertEqual(model_id('http://local', 'm')['digest'], 'sha256:abc')
        with patch('provenance.urlopen', side_effect=OSError('unavailable')):
            self.assertIsNone(model_id('http://local', 'm')['digest'])

    def test_grouping_reports_failures_and_duplicates(self):
        row={'schema_version':2,'method':'level3','problem':'x','total_seconds':1,
             'problem_metadata':{'library':'pandas','api_change_id':'a'},
             'attempts':[{'failure':'runtime_error'}]}
        result=summarize([row,row], group_by='library')['level3 / pandas']
        self.assertEqual(result['duplicate_problem_records'], 1)
        self.assertEqual(result['unique_api_changes'], 1)
        self.assertEqual(result['attempt_failures']['runtime_error'], 2)

class OrderAndAuditTests(unittest.TestCase):
    def test_method_order_is_stable_and_contains_all_methods(self):
        from experiment import method_order
        methods = ['level1', 'level2', 'level3']
        self.assertEqual(method_order(methods, 'p1'), method_order(methods, 'p1'))
        self.assertCountEqual(method_order(methods, 'p1'), methods)
        self.assertEqual(method_order([], 'p1'), [])

    def test_audit_requires_old_success_and_expected_target_error(self):
        from benchmark_audit import audit
        from executor import Execution
        from pathlib import Path
        import json
        import tempfile
        p={'id':'p','library':'numpy','old_image':'old','target_image':'new',
           'expected_error_contains':'removed', 'development_cases':[1], 'held_out_cases':[2]}
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'problem.json').write_text(json.dumps(p))
            (folder/'source.py').write_text('source')
            (folder/'harness.py').write_text('harness')
            def execute(image, source, cases, harness, timeout):
                return Execution(True, outputs=[1]) if image == 'old' else Execution(False, traceback='removed API', failure='runtime_error')
            with patch('benchmark_audit.image_id', return_value={'id':'digest','error':None}), patch('benchmark_audit.run', side_effect=execute):
                self.assertTrue(audit(folder)['eligible'])
            p['expected_error_contains']='different'
            (folder/'problem.json').write_text(json.dumps(p))
            with patch('benchmark_audit.image_id', return_value={'id':'digest','error':None}), patch('benchmark_audit.run', side_effect=execute):
                self.assertFalse(audit(folder)['eligible'])
