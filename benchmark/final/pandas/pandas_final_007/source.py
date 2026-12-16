import pandas as pd
from io import StringIO

def solve(data):
    frame = pd.read_csv(StringIO(data), error_bad_lines=False)
    return frame.to_numpy().tolist()
