import numpy as np
from sklearn.preprocessing import OneHotEncoder

def solve(data):
    encoder = OneHotEncoder()
    encoder.fit(data)
    return encoder.get_feature_names_out().tolist()
