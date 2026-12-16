import numpy as np

def solve(data):
    samples = np.asarray(data, dtype=np.float)
    centered = samples - samples.mean()
    return {"centered": centered.tolist(), "energy": float(np.dot(centered, centered))}
