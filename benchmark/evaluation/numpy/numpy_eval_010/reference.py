import numpy as np

def solve(data):
    parsed = [int(item) for item in data]
    return {"values": parsed, "total": sum(parsed)}
