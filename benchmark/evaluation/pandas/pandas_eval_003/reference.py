import pandas as pd

def solve(data):
    first = pd.DataFrame(data["first"])
    second = pd.DataFrame(data["second"])
    combined = pd.concat([first, second], ignore_index=True)
    return combined
