import pandas as pd

def solve(data):
    frame = pd.DataFrame(data["table"])
    found = frame.lookup(data["rows"], data["cols"])
    return found.tolist()
