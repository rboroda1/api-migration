import pandas as pd

def solve(data):
    frame = pd.DataFrame(data["table"])
    return frame.lookup(data["rows"], data["columns"]).tolist()
