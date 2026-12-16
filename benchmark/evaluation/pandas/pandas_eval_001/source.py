import pandas as pd

def solve(data):
    frame = pd.DataFrame(data)
    return {name: int(column.max()-column.min()) for name, column in frame.iteritems()}
