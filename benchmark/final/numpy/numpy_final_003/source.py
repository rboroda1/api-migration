import numpy as np

def solve(values):
    mask = np.asarray(values, dtype=np.bool)
    return {"selected": np.flatnonzero(mask).tolist(), "count": int(mask.sum())}
