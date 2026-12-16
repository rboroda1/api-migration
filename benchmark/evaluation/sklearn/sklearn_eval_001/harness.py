"""Standalone Docker harness for JSON-input benchmarks with structured outputs.

Use as a benchmark harness.py. The model only receives source.py. Serialization
is strict: unsupported objects fail rather than silently losing information.
"""
import contextlib
import io
import json
import math
import random
import sys
import traceback
import numpy as np

try:
    import pandas as pd
except ImportError:
    pd = None


def encode(value):
    if pd is not None and value is pd.NA:
        return {'type': 'pandas.NA'}
    if pd is not None and value is pd.NaT:
        return {'type': 'pandas.NaT'}
    if pd is not None and isinstance(value, pd.Timestamp):
        return {'type': 'pandas.Timestamp', 'value': value.isoformat()}
    if pd is not None and isinstance(value, pd.DataFrame):
        return {'type': 'pandas.DataFrame', 'index': encode(value.index),
                'columns': encode(value.columns), 'dtypes': [str(t) for t in value.dtypes],
                'values': [[encode(v) for v in row] for row in value.itertuples(index=False, name=None)]}
    if pd is not None and isinstance(value, pd.Series):
        return {'type': 'pandas.Series', 'name': encode(value.name), 'index': encode(value.index),
                'dtype': str(value.dtype), 'values': [encode(v) for v in value.tolist()]}
    if pd is not None and isinstance(value, pd.Index):
        return {'type': 'pandas.Index', 'index_class': type(value).__name__, 'dtype': str(value.dtype),
                'names': [encode(v) for v in value.names], 'values': [encode(v) for v in value.tolist()]}
    if isinstance(value, np.ndarray):
        return {'type': 'numpy.ndarray', 'dtype': str(value.dtype), 'shape': list(value.shape),
                'values': encode(value.tolist())}
    if isinstance(value, np.generic):
        return {'type': 'numpy.scalar', 'dtype': str(value.dtype), 'value': encode(value.item())}
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            return {'type': 'float.nonfinite', 'value': 'nan' if math.isnan(value) else ('inf' if value > 0 else '-inf')}
        return value
    if type(value) in (list, tuple):
        return {'type': 'tuple' if type(value) is tuple else 'list', 'values': [encode(v) for v in value]}
    if type(value) is dict:
        if not all(type(k) is str for k in value):
            raise TypeError('Only string dictionary keys are supported')
        return {'type': 'dict', 'values': {k: encode(v) for k, v in value.items()}}
    raise TypeError('Unsupported benchmark output type: ' + type(value).__name__)


payload = json.load(sys.stdin)
random.seed(0)
np.random.seed(0)
namespace = {'__name__': 'migration_candidate', '__file__': 'candidate.py'}
captured = io.StringIO()
try:
    with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
        exec(compile(payload['source'], 'candidate.py', 'exec'), namespace)
        outputs = [encode(namespace['solve'](case)) for case in payload['cases']]
    result = {'ok': True, 'outputs': outputs, 'captured': captured.getvalue()}
except Exception:
    result = {'ok': False, 'traceback': traceback.format_exc(), 'captured': captured.getvalue()}
print(json.dumps(result, allow_nan=False))
