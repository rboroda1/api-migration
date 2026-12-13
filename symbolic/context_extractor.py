"""Conservative source-local traceback and AST context extraction.

Locations use Python AST's one-based lines and zero-based UTF-8 byte columns.
A line may contain multiple calls; no call is selected in that case.
"""
import ast
import re

_FRAME = re.compile(r'^\s*File "([^"]+)", line (\d+)(?:, in .*)?\s*$')


def extract_context(source, traceback, source_filename="candidate.py"):
    frames = [{"file": m.group(1), "line": int(m.group(2))}
              for line in traceback.splitlines() if (m := _FRAME.match(line))]
    # The innermost matching frame points to the last invocation in this file.
    matching = [frame for frame in frames if frame["file"] == source_filename]
    result = {"status": "missing_source_frame", "source_filename": source_filename,
              "source_frames": matching, "location": None, "candidates": [], "imports": []}
    if not matching:
        return result
    location = matching[-1]
    result["location"] = location
    try:
        tree = ast.parse(source, filename=source_filename)
    except SyntaxError as error:
        result.update(status="invalid_source", error=str(error))
        return result
    lines = source.splitlines()
    if location["line"] < 1 or location["line"] > len(lines):
        result["status"] = "invalid_line"
        return result
    # Include imports as potential context, without claiming name resolution.
    result["imports"] = [
        {"source": ast.get_source_segment(source, node), "line": node.lineno,
         "names": [{"name": alias.name, "alias": alias.asname} for alias in node.names]}
        for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
    ]
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and node.lineno <= location["line"] <= node.end_lineno]
    calls.sort(key=lambda node: (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset))
    for node in calls:
        parent = parents.get(node)
        assignment = None
        enclosing = None
        while parent is not None:
            if assignment is None and isinstance(parent, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
                assignment = ast.get_source_segment(source, parent)
            if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                enclosing = parent.name
                break
            parent = parents.get(parent)
        result["candidates"].append({
            "function": ast.get_source_segment(source, node.func),
            "source": ast.get_source_segment(source, node),
            "location": {"line": node.lineno, "column": node.col_offset,
                         "end_line": node.end_lineno, "end_column": node.end_col_offset},
            "positional_arguments": [ast.get_source_segment(source, arg) for arg in node.args],
            "keyword_arguments": [{"name": kw.arg, "value": ast.get_source_segment(source, kw.value)}
                                  for kw in node.keywords],
            "assignment": assignment, "enclosing_scope": enclosing,
        })
    result["status"] = "unique" if len(calls) == 1 else "ambiguous" if calls else "no_call_on_line"
    result["source_line"] = lines[location["line"] - 1]
    return result
