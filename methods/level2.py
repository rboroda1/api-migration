"""Method 2: augment the baseline prompt with deterministic AST context."""
import time
from methods import level1
from symbolic.context_extractor import extract_context


def migrate(source, traceback, library, old_version, target_version, config, *, feedback=None):
    start = time.monotonic()
    context = extract_context(source, traceback)
    seconds = time.monotonic() - start
    result = level1.migrate(source, traceback, library, old_version, target_version, config,
                            context=context, feedback=feedback)
    result.method_info = {"symbolic_context": context, "symbolic_analysis_seconds": seconds}
    return result
