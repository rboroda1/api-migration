"""Conservative source-local traceback and AST context extraction.

Locations use Python AST's one-based lines and zero-based UTF-8 byte columns.
A line may contain multiple calls. Error-message evidence narrows candidates
only when it identifies a single call; otherwise ambiguity is preserved.
"""
import ast
import re

_FRAME = re.compile(r'^\s*File "([^"]+)", line (\d+)(?:, in .*)?\s*$')


def _call_name(call):
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def _narrow_by_exception(calls, traceback):
    """Return unique error-message matches, without guessing from execution order.

    AttributeError is evidence of an attribute access, not a guarantee of root
    cause; dynamic dispatch and exceptions raised inside libraries can mislead.
    Unexpected-keyword messages must match both the keyword and callable name.
    """
    lines = traceback.rstrip().splitlines()
    if not lines:
        return None, None
    last = lines[-1]
    attr = re.search(r"^AttributeError: .+ has no attribute ['\"]([^'\"]+)['\"]", last)
    if attr:
        name = attr.group(1)
        matches = [call for call in calls if isinstance(call.func, ast.Attribute) and call.func.attr == name]
        return matches, {"kind": "missing_attribute", "name": name}
    keyword = re.search(r"^TypeError: ([\w.]+)\(\) got an unexpected keyword argument ['\"]([^'\"]+)['\"]", last)
    if keyword:
        parts = keyword.group(1).split('.')
        function_name = parts[-2] if len(parts) > 1 and parts[-1] in ('__init__', '__new__') else parts[-1]
        keyword_name = keyword.group(2)
        matches = [call for call in calls if _call_name(call) == function_name and
                   any(item.arg == keyword_name for item in call.keywords)]
        return matches, {"kind": "unexpected_keyword", "callable": function_name, "keyword": keyword_name}
    return None, None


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
    result["all_candidates"] = list(result["candidates"])
    result["selection"] = {"method": "line_only"}
    if len(calls) > 1:
        matches, evidence = _narrow_by_exception(calls, traceback)
        if matches is not None and len(matches) == 1:
            index = calls.index(matches[0])
            result["candidates"] = [result["candidates"][index]]
            result["selection"] = {"method": "exception_message", "evidence": evidence,
                                   "warning": "Syntactic match, not proof of the failing call"}
        elif evidence is not None:
            result["selection"] = {"method": "unresolved", "evidence": evidence,
                                   "matching_calls": len(matches)}
    count = len(result["candidates"])
    result["status"] = "unique" if count == 1 else "ambiguous" if count else "no_call_on_line"
    result["source_line"] = lines[location["line"] - 1]
    return result
