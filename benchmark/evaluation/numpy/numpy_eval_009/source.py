import numpy as np

def solve(data):
    matrix = np.asarray(data, dtype=np.bool)
    return matrix.sum(axis=1).tolist()
