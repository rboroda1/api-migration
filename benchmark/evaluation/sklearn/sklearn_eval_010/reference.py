import numpy as np
from sklearn.linear_model import LinearRegression

def solve(data):
    model = LinearRegression()
    model.fit(data["x"], data["y"])
    return model.predict(data["x"]).tolist()
