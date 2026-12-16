import numpy as np

def solve(data):
    samples = np.asarray(data, dtype=float)
    return {"mean": float(samples.mean()), "variance": float(samples.var())}
