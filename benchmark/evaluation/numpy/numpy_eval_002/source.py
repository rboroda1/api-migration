import numpy as np

def solve(data):
    bins = np.asarray(data, dtype=np.int)
    return {"minimum": int(bins.min()), "span": int(bins.max()-bins.min())}
