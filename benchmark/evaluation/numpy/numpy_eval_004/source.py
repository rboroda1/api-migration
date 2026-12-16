import numpy as np

def solve(data):
    signals = np.asarray(data, dtype=np.complex)
    return np.abs(signals).tolist()
