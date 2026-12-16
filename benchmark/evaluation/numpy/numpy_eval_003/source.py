import numpy as np

def solve(data):
    samples = np.asarray(data, dtype=np.float)
    return {"mean": float(samples.mean()), "variance": float(samples.var())}
