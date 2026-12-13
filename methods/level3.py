"""Method 3: model-proposed JSON instructions, applied by the AST engine."""
import json
import time
from llm import generate
from methods.level1 import MigrationResult
from symbolic.context_extractor import extract_context
from symbolic.dsl import DSLFailure, SCHEMA, parse_and_validate
from symbolic.transformer import transform


def migrate(source, traceback, library, old_version, target_version, config, *, feedback=None):
    start = time.monotonic()
    context = extract_context(source, traceback)
    info = {"symbolic_context": context, "symbolic_analysis_seconds": time.monotonic() - start}
    prompt = (f"Update the following Python program for {library} {target_version}; "
              f"it originally used {library} {old_version}. Preserve its original functionality "
              "and make only necessary changes. Return JSON instructions only, not Python source. "
              "Edit only the uniquely identified call. Use supported operations rename_function "
              "(new_name), rename_argument (old_name, new_name), remove_argument (name), "
              "add_argument (name, value), replace_argument (name, value), reorder_arguments "
              "(order: zero-based permutation of all positional argument indices). Values must be "
              "JSON literals, not Python expressions. Return an object with a nonempty operations list.\n\n"
              f"Original source:\n{source}\n\nTarget environment traceback:\n{traceback}\n\n"
              "Deterministically extracted context:\n" + json.dumps(context, indent=2))
    if feedback:
        prompt += "\n\nPrevious attempt feedback (start again from original source):\n" + feedback
    if context["status"] != "unique":
        info["error"] = "A uniquely identified call is required: " + context["status"]
        return MigrationResult("", prompt, "", {}, info, "ambiguous_error_localization")
    generation = generate(prompt, config.model, config.host, config.temperature, config.seed,
                          config.llm_timeout, schema=SCHEMA)
    inference = {"input_tokens": generation.input_tokens, "output_tokens": generation.output_tokens,
                 "seconds": generation.seconds, **generation.metadata}
    start = time.monotonic()
    try:
        instructions = parse_and_validate(generation.text)
        info["instructions"] = instructions
        candidate = transform(source, context, instructions)
    except DSLFailure as error:
        info["error"] = str(error)
        info["transformation_seconds"] = time.monotonic() - start
        return MigrationResult("", prompt, generation.text, inference, info, error.category)
    info["transformation_seconds"] = time.monotonic() - start
    return MigrationResult(candidate, prompt, generation.text, inference, info)
