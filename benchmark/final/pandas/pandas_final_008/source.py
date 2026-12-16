import pandas as pd

def solve(data):
    value = pd.Categorical(data, categories=["red", "blue", "green"])
    value.remove_unused_categories(inplace=True)
    return {"values": value.tolist(), "categories": value.categories.tolist()}
