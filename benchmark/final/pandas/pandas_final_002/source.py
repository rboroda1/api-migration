import pandas as pd

def solve(data):
    first = pd.DataFrame(data["first"])
    second = pd.DataFrame(data["second"])
    joined = first.append(second, ignore_index=True)
    return {"columns": joined.columns.tolist(), "rows": joined.values.tolist()}
