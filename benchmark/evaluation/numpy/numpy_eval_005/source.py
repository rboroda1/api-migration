import numpy as np

def solve(data):
    labels = np.asarray(data, dtype=np.str)
    return np.char.lower(labels).tolist()
