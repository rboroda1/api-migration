import numpy as np

def solve(data):
    matrix = np.asarray(data, dtype=bool)
    return matrix.sum(axis=1).tolist()
