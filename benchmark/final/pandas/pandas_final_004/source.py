import pandas as pd

def solve(data):
    left = pd.Series(data["left"])
    right = pd.Series(data["right"])
    merged = left.append(right, ignore_index=True)
    return merged.tolist()
