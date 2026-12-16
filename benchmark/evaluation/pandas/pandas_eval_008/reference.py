import pandas as pd

def solve(data):
    values = pd.Categorical(data, categories=["low", "medium", "high"])
    values = values.remove_unused_categories()
    return {"values": values.tolist(), "categories": values.categories.tolist()}
