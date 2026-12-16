import pandas as pd

def solve(data):
    frame = pd.DataFrame(data["table"])
    found = __import__("numpy").asarray([frame.loc[r, c] for r, c in zip(data["rows"], data["cols"])])
    return found.tolist()
