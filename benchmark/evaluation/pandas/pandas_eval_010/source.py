import pandas as pd

def solve(data):
    frame = pd.DataFrame(data)
    return frame.drop("discard", 1)
