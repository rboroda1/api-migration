import numpy as np

def solve(values):
    numbers = np.asarray(values, dtype=np.complex)
    return np.abs(numbers).tolist()
