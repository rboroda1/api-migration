"""Straightforward change metrics; AST metric compares node-type count histograms."""
import ast
from collections import Counter
import difflib


def _diff(a, b):
    additions = removals = 0
    for line in difflib.ndiff(a.splitlines(), b.splitlines()):
        additions += line.startswith('+ ')
        removals += line.startswith('- ')
    return {"lines_added": additions, "lines_removed": removals, "patch_size": additions + removals}


def changes(original, candidate):
    result = {"raw": _diff(original, candidate), "normalized": None, "ast_node_count_distance": None}
    try:
        before, after = ast.parse(original), ast.parse(candidate)
        result["normalized"] = _diff(ast.unparse(before), ast.unparse(after))
        left = Counter(type(n).__name__ for n in ast.walk(before))
        right = Counter(type(n).__name__ for n in ast.walk(after))
        result["ast_node_count_distance"] = sum(abs(left[k] - right[k]) for k in left.keys() | right.keys())
    except SyntaxError:
        pass
    return result
