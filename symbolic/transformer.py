"""Apply validated DSL operations to exactly one AST call."""
import ast
from symbolic.dsl import DSLFailure, validate


def _literal_node(value):
    if type(value) is list:
        return ast.List(elts=[_literal_node(v) for v in value], ctx=ast.Load())
    if type(value) is dict:
        return ast.Dict(keys=[ast.Constant(value=k) for k in value], values=[_literal_node(v) for v in value.values()])
    return ast.Constant(value=value)


def transform(source, context, instructions):
    validate(instructions)
    if context.get("status") != "unique" or len(context.get("candidates", [])) != 1:
        raise DSLFailure("ambiguous_error_localization", "A uniquely located call is required")
    tree = ast.parse(source)
    loc = context["candidates"][0]["location"]
    matches = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and
               (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset) ==
               (loc["line"], loc["column"], loc["end_line"], loc["end_column"])]
    if len(matches) != 1 or ast.get_source_segment(source, matches[0]) != context["candidates"][0]["source"]:
        raise DSLFailure("ambiguous_error_localization", "Target no longer uniquely matches source")
    call = matches[0]
    for op in instructions["operations"]:
        name = op["operation"]
        if name == "rename_function":
            if isinstance(call.func, ast.Name):
                call.func.id = op["new_name"]
            elif isinstance(call.func, ast.Attribute):
                call.func.attr = op["new_name"]
            else:
                raise DSLFailure("invalid_transformation_precondition", "Function is not a name or attribute")
        elif name == "reorder_arguments":
            order = op["order"]
            if any(isinstance(arg, ast.Starred) for arg in call.args) or sorted(order) != list(range(len(call.args))):
                raise DSLFailure("invalid_transformation_precondition", "order must be a permutation of all positional indices without starred arguments")
            call.args = [call.args[i] for i in order]
        else:
            if any(kw.arg is None for kw in call.keywords):
                raise DSLFailure("invalid_transformation_precondition", "Cannot safely edit keywords with **kwargs")
            old = op.get("old_name", op.get("name"))
            existing = [kw for kw in call.keywords if kw.arg == old]
            if name == "add_argument":
                if existing:
                    raise DSLFailure("invalid_transformation_precondition", "Keyword already exists")
                call.keywords.append(ast.keyword(arg=op["name"], value=_literal_node(op["value"])))
            else:
                if len(existing) != 1:
                    raise DSLFailure("invalid_transformation_precondition", "Expected exactly one matching keyword")
                if name == "remove_argument":
                    call.keywords.remove(existing[0])
                elif name == "replace_argument":
                    existing[0].value = _literal_node(op["value"])
                elif name == "rename_argument":
                    if any(kw.arg == op["new_name"] for kw in call.keywords):
                        raise DSLFailure("invalid_transformation_precondition", "New keyword already exists")
                    existing[0].arg = op["new_name"]
    ast.fix_missing_locations(tree)
    result = ast.unparse(tree) + "\n"
    try:
        compile(result, "candidate.py", "exec")
    except (SyntaxError, ValueError, TypeError) as error:
        raise DSLFailure("invalid_transformation_precondition", str(error)) from error
    return result
