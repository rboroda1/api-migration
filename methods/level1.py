"""Unassisted source-to-source baseline. No program analysis precedes the call."""
from dataclasses import dataclass
import re
from llm import generate


@dataclass
class MigrationResult:
    source: str
    prompt: str
    raw_response: str
    inference: dict
    method_info: dict
    failure: str = ""


def migrate(source, traceback, library, old_version, target_version, config, *, context=None, feedback=None):
    prompt = (f"Update the following Python program for {library} {target_version}; "
              f"it originally used {library} {old_version}. Preserve its original functionality "
              "and make only necessary changes. Return the complete Python source code only.\n\n"
              f"Original source:\n{source}\n\nTarget environment traceback:\n{traceback}")
    if context is not None:
        import json
        prompt += "\n\nDeterministically extracted context (candidates may be ambiguous):\n" + json.dumps(context, indent=2)
    if feedback:
        prompt += "\n\nPrevious attempt feedback (start again from original source):\n" + feedback
    result = generate(prompt, config.model, config.host, config.temperature, config.seed, config.llm_timeout)
    text = result.text.strip()
    match = re.fullmatch(r"```(?:python)?\s*\n(.*?)\n```\s*", text, re.DOTALL | re.IGNORECASE)
    if match:
        text = match.group(1)
    return MigrationResult(text + "\n", prompt, result.text,
                           {"input_tokens": result.input_tokens, "output_tokens": result.output_tokens,
                            "seconds": result.seconds, **result.metadata}, {})
