import ast
from pathlib import Path
import unittest
from symbolic.context_extractor import extract_context
from symbolic.dsl import DSLFailure
from symbolic.transformer import transform

ROOT = Path(__file__).resolve().parents[1]


def traceback(line, error):
    return f'Traceback (most recent call last):\n  File "candidate.py", line {line}, in solve\n{error}\n'


class EvidenceLocalizationTests(unittest.TestCase):
    def test_reported_pandas_cases(self):
        cases = {
            '001': (5, "AttributeError: 'DataFrame' object has no attribute 'iteritems'", 'table.iteritems'),
            '003': (5, "AttributeError: 'Series' object has no attribute 'iteritems'", 'series.iteritems'),
            '005': (5, "AttributeError: 'DataFrame' object has no attribute 'lookup'", 'frame.lookup'),
            '006': (5, "TypeError: read_csv() got an unexpected keyword argument 'squeeze'", 'pd.read_csv'),
            '007': (5, "TypeError: read_csv() got an unexpected keyword argument 'error_bad_lines'", 'pd.read_csv'),
        }
        for suffix, (line, error, function) in cases.items():
            with self.subTest(problem=suffix):
                source = (ROOT / f'benchmark/final/pandas/pandas_final_{suffix}/source.py').read_text()
                context = extract_context(source, traceback(line, error))
                self.assertEqual(context['status'], 'unique')
                self.assertGreater(len(context['all_candidates']), 1)
                self.assertEqual(context['candidates'][0]['function'], function)
                self.assertEqual(context['selection']['method'], 'exception_message')

    def test_transform_targets_inner_call_only(self):
        source = 'x = frame.lookup(rows, cols).tolist()\n'
        ctx = extract_context(source, traceback(1, "AttributeError: 'DataFrame' object has no attribute 'lookup'"))
        result = transform(source, ctx, {'operations':[{'operation':'rename_function','new_name':'get'}]})
        self.assertEqual(ast.dump(ast.parse(result)), ast.dump(ast.parse('x = frame.get(rows, cols).tolist()')))

    def test_keyword_and_callable_must_both_match(self):
        source = 'x = outer(inner(squeeze=True), squeeze=True)\n'
        ctx = extract_context(source, traceback(1, "TypeError: outer() got an unexpected keyword argument 'squeeze'"))
        self.assertEqual(ctx['candidates'][0]['function'], 'outer')
        self.assertEqual(ctx['status'], 'unique')
        ctx = extract_context(source, traceback(1, "TypeError: other() got an unexpected keyword argument 'squeeze'"))
        self.assertEqual(ctx['status'], 'ambiguous')
        self.assertEqual(ctx['selection']['matching_calls'], 0)

    def test_repeated_matches_are_ambiguous(self):
        source = 'x = first.iteritems() + second.iteritems()\n'
        ctx = extract_context(source, traceback(1, "AttributeError: 'DataFrame' object has no attribute 'iteritems'"))
        self.assertEqual(ctx['status'], 'ambiguous')
        self.assertEqual(ctx['selection']['matching_calls'], 2)
        with self.assertRaises(DSLFailure):
            transform(source, ctx, {'operations':[{'operation':'rename_function','new_name':'items'}]})

    def test_unrelated_errors_do_not_trigger_guess(self):
        source = 'x = outer(inner())\n'
        for error in ('ValueError: failed', "AttributeError: 'Other' object has no attribute 'missing'"):
            with self.subTest(error=error):
                self.assertEqual(extract_context(source, traceback(1, error))['status'], 'ambiguous')

    def test_constructor_error(self):
        source = 'x = Estimator(inner(), old=True)\n'
        ctx = extract_context(source, traceback(1, "TypeError: Estimator.__init__() got an unexpected keyword argument 'old'"))
        self.assertEqual(ctx['status'], 'unique')
        self.assertEqual(ctx['candidates'][0]['function'], 'Estimator')


if __name__ == '__main__':
    unittest.main()
