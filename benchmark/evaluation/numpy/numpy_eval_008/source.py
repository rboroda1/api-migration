import numpy as np

def solve(data):
    matrix = np.asarray(data, dtype=np.float)
    return {"means": matrix.mean(axis=0).tolist(), "rows": int(matrix.shape[0])}
