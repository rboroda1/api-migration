import numpy as np

def solve(data):
    a = np.asarray(data, dtype=bool)
    return {"mask": a, "count": int(a.sum())}
