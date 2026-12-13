import ast
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from llm import Generation
from methods.level3 import migrate
from symbolic.context_extractor import extract_context
from symbolic.dsl import DSLFailure, parse_and_validate
from symbolic.transformer import transform


def context(source):
    return extract_context(source, '  File "candidate.py", line 1, in f\nTypeError: x')


def apply(source, operation):
    return transform(source, context(source), {"operations": [operation]})


class DSLTests(unittest.TestCase):
    def test_all_operations(self):
        examples = [
            ('x = obj.old(1)', {'operation':'rename_function','new_name':'new'}, 'x = obj.new(1)'),
            ('x = f(a=1)', {'operation':'rename_argument','old_name':'a','new_name':'b'}, 'x = f(b=1)'),
            ('x = f(a=1)', {'operation':'remove_argument','name':'a'}, 'x = f()'),
            ('x = f()', {'operation':'add_argument','name':'a','value':{'x':[None,True,3]}}, "x = f(a={'x': [None, True, 3]})"),
            ('x = f(a=1)', {'operation':'replace_argument','name':'a','value':False}, 'x = f(a=False)'),
            ('x = f(1, 2, 3)', {'operation':'reorder_arguments','order':[2,0,1]}, 'x = f(3, 1, 2)'),
        ]
        for source, op, expected in examples:
            with self.subTest(op=op):
                self.assertEqual(ast.dump(ast.parse(apply(source, op))), ast.dump(ast.parse(expected)))

    def test_invalid_dsl(self):
        examples = ['not json', '{"operations":[],"operations":[]}', '{"operations": []}',
                    '{"operations":[{"operation":"evil"}]}',
                    '{"operations":[{"operation":"rename_function"}]}',
                    '{"operations":[{"operation":"remove_argument","name":"class"}]}',
                    '{"operations":[{"operation":"add_argument","name":"a","value":NaN}]}',
                    '{"operations":[{"operation":"reorder_arguments","order":[true]}]}']
        for data in examples:
            with self.subTest(data=data), self.assertRaises(DSLFailure):
                parse_and_validate(data)

    def test_preconditions(self):
        examples = [
            ('f(a=1)', {'operation':'add_argument','name':'a','value':1}),
            ('f(a=1,b=2)', {'operation':'rename_argument','old_name':'a','new_name':'b'}),
            ('f()', {'operation':'remove_argument','name':'missing'}),
            ('f(a=1, **kw)', {'operation':'replace_argument','name':'a','value':2}),
            ('f(1, 2)', {'operation':'reorder_arguments','order':[0,0]}),
            ('f(*args)', {'operation':'reorder_arguments','order':[0]}),
        ]
        for source, op in examples:
            with self.subTest(source=source), self.assertRaises(DSLFailure):
                apply(source, op)

    def test_other_nodes_unchanged_and_source_mismatch(self):
        source = 'a = f(x=1)\nb = f(x=2)\n'
        result = apply(source, {'operation':'rename_argument','old_name':'x','new_name':'y'})
        self.assertEqual(ast.dump(ast.parse(result).body[1]), ast.dump(ast.parse(source).body[1]))
        ctx = context(source)
        with self.assertRaises(DSLFailure):
            transform('a = g(x=1)\nb = f(x=2)\n', ctx, {'operations':[{'operation':'remove_argument','name':'x'}]})

    def test_method_failure_records_raw_and_does_not_fallback(self):
        config = SimpleNamespace(model='test', host='local', temperature=0, seed=42, llm_timeout=1)
        with patch('methods.level3.generate', return_value=Generation('{"operations":[{"operation":"unknown"}]}', 1, 2, 0.1, {})):
            result = migrate('f()', '  File "candidate.py", line 1, in f', 'lib', '1', '2', config)
        self.assertEqual(result.failure, 'unsupported_dsl_transformation')
        self.assertIn('unknown', result.raw_response)
        self.assertEqual(result.source, '')

    def test_ambiguous_never_calls_llm(self):
        config = SimpleNamespace()
        with patch('methods.level3.generate') as generate:
            result = migrate('f(g())', '  File "candidate.py", line 1, in f', 'lib', '1', '2', config)
        self.assertEqual(result.failure, 'ambiguous_error_localization')
        generate.assert_not_called()


if __name__ == '__main__':
    unittest.main()
