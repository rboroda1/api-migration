import pandas as pd

def solve(data):
    first = pd.Series(data["a"])
    second = pd.Series(data["b"])
    joined = first.append(second, ignore_index=True)
    return {"values": joined.tolist(), "sum": int(joined.sum())}
