import numpy as np
from sklearn.preprocessing import OneHotEncoder

def solve(data):
    encoder = OneHotEncoder(sparse_output=False)
    return encoder.fit_transform(data)
