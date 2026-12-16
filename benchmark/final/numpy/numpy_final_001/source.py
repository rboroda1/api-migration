import numpy as np

def solve(values):
    values = np.asarray(values, dtype=np.int)
    return (values * 2).tolist()
