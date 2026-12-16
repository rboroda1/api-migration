import numpy as np

def solve(values):
    data = np.asarray(values, dtype=np.object)
    return {"values": data.tolist(), "size": int(data.size)}
