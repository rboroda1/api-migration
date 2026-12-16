import pandas as pd

def solve(data):
    frame = pd.DataFrame({"value": data})
    return frame.to_csv(index=False, line_terminator="\n")
