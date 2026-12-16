import pandas as pd

def solve(data):
    from io import StringIO
    frame = pd.read_csv(StringIO(data), error_bad_lines=False)
    return frame.to_numpy().tolist()
