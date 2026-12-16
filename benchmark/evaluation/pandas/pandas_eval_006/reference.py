import pandas as pd

def solve(data):
    from io import StringIO
    values = pd.read_csv(StringIO(data)).squeeze("columns")
    return {"maximum": int(values.max()), "count": int(values.size)}
