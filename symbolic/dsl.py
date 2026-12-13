"""JSON DSL validation, independent of the model and AST transformation."""
import json
import keyword
import math


class DSLFailure(ValueError):
    def __init__(self, category, message):
        super().__init__(message)
        self.category = category


FIELDS = {
    "rename_function": {"new_name": "identifier"},
    "rename_argument": {"old_name": "identifier", "new_name": "identifier"},
    "remove_argument": {"name": "identifier"},
    "add_argument": {"name": "identifier", "value": "literal"},
    "replace_argument": {"name": "identifier", "value": "literal"},
    "reorder_arguments": {"order": "order"},
}
# JSON literals only: null, booleans, finite numbers, strings, lists, string-keyed objects.
LITERAL_SCHEMA = {"anyOf": [{"type": t} for t in ("null", "boolean", "number", "string", "array", "object")]}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["operations"],
          "properties": {"operations": {"type": "array", "minItems": 1, "items": {"oneOf": [
              {"type": "object", "additionalProperties": False,
               "required": ["operation", *fields],
               "properties": {"operation": {"const": name}, **{
                   key: ({"type": "string"} if kind == "identifier" else
                         {"type": "array", "items": {"type": "integer", "minimum": 0}} if kind == "order"
                         else LITERAL_SCHEMA) for key, kind in fields.items()}}}
              for name, fields in FIELDS.items()]}}}}


def _literal(value):
    if value is None or type(value) in (bool, int, str):
        return True
    if type(value) is float:
        return math.isfinite(value)
    if type(value) is list:
        return all(_literal(item) for item in value)
    if type(value) is dict:
        return all(type(k) is str and _literal(v) for k, v in value.items())
    return False


def _reject_constant(value):
    raise ValueError("non-finite JSON number: " + value)


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON field: " + key)
        obj[key] = value
    return obj


def parse_and_validate(text):
    try:
        data = json.loads(text, parse_constant=_reject_constant, object_pairs_hook=_unique_object)
    except (ValueError, RecursionError) as error:
        raise DSLFailure("invalid_dsl_output", f"Invalid JSON: {error}") from error
    validate(data)
    return data


def validate(data):
    if type(data) is not dict or set(data) != {"operations"} or type(data["operations"]) is not list or not data["operations"]:
        raise DSLFailure("invalid_dsl_output", "Expected an object containing a nonempty operations list")
    for op in data["operations"]:
        if type(op) is not dict or type(op.get("operation")) is not str:
            raise DSLFailure("invalid_dsl_output", "Each operation must name an operation")
        name = op["operation"]
        if name not in FIELDS:
            raise DSLFailure("unsupported_dsl_transformation", f"Unsupported operation: {name}")
        fields = FIELDS[name]
        if set(op) != {"operation", *fields}:
            raise DSLFailure("invalid_dsl_output", f"Incorrect fields for {name}")
        for field, kind in fields.items():
            value = op[field]
            if kind == "identifier" and (type(value) is not str or not value.isidentifier() or keyword.iskeyword(value)):
                raise DSLFailure("invalid_dsl_output", f"{field} must be a Python identifier")
            if kind == "literal" and not _literal(value):
                raise DSLFailure("invalid_dsl_output", f"{field} must be a supported JSON literal")
            if kind == "order" and (type(value) is not list or any(type(i) is not int or i < 0 for i in value)):
                raise DSLFailure("invalid_dsl_output", "order must contain nonnegative integer indices")
