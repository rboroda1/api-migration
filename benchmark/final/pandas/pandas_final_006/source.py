import pandas as pd
from io import StringIO

def solve(data):
    column = pd.read_csv(StringIO(data), squeeze=True)
    return {"values": column.tolist(), "sum": int(column.sum())}
