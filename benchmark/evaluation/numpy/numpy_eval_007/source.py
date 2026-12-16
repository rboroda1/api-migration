import numpy as np

def solve(data):
    bins = np.asarray(data, dtype=np.int)
    counts = np.bincount(bins, minlength=4)
    return counts.tolist()
