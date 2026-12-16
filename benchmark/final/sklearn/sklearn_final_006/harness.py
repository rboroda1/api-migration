import contextlib
import io
import json
import random
import sys
import traceback
import numpy as np

payload = json.load(sys.stdin)
random.seed(0)
np.random.seed(0)
namespace = {"__name__": "migration_candidate", "__file__": "candidate.py"}
captured = io.StringIO()
try:
    with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
        exec(compile(payload["source"], "candidate.py", "exec"), namespace)
        outputs = [namespace["solve"](case) for case in payload["cases"]]
    result = {"ok": True, "outputs": outputs, "captured": captured.getvalue()}
except Exception:
    result = {"ok": False, "traceback": traceback.format_exc(), "captured": captured.getvalue()}
print(json.dumps(result, allow_nan=False))
