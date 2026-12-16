import numpy as np

def solve(values):
    labels = np.asarray(values, dtype=np.str)
    return [label.upper() for label in labels]
