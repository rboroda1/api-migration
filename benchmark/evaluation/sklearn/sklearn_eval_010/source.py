import numpy as np
from sklearn.linear_model import LinearRegression

def solve(data):
    model = LinearRegression(normalize=True)
    model.fit(data["x"], data["y"])
    return model.predict(data["x"]).tolist()
