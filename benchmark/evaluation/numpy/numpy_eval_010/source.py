import numpy as np

def solve(data):
    parsed = [np.int(item) for item in data]
    return {"values": parsed, "total": sum(parsed)}
