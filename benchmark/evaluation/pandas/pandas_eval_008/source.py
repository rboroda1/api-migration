import pandas as pd

def solve(data):
    values = pd.Categorical(data, categories=["low", "medium", "high"])
    values.remove_unused_categories(inplace=True)
    return {"values": values.tolist(), "categories": values.categories.tolist()}
