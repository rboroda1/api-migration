import pandas as pd

def solve(data):
    from io import StringIO
    frame = pd.read_csv(StringIO(data), on_bad_lines="skip")
    return frame.to_numpy().tolist()
