import numpy as np

def solve(data):
    labels = np.asarray(data, dtype=str)
    return np.char.lower(labels).tolist()
