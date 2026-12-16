import numpy as np

def solve(data):
    signals = np.asarray(data, dtype=complex)
    return np.abs(signals).tolist()
