import numpy as np

def solve(values):
    values = np.asarray(values, dtype=np.float)
    return (values / 2).tolist()
