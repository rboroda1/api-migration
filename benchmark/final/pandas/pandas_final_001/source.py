import pandas as pd

def solve(data):
    table = pd.DataFrame(data)
    return {name: int(column.sum()) for name, column in table.iteritems()}
