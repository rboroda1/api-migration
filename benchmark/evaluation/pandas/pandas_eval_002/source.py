import pandas as pd

def solve(data):
    series = pd.Series(data)
    return [int(index) for index, value in series.iteritems() if value > 2]
