import pandas as pd

def solve(values):
    series = pd.Series(values)
    return [[int(index), int(value)] for index, value in series.iteritems()]
