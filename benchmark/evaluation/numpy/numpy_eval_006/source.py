import numpy as np

def solve(data):
    items = np.asarray(data, dtype=np.object)
    return [item for item in items.tolist() if item is not None]
