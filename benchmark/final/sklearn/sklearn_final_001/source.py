from sklearn.preprocessing import OneHotEncoder

def solve(data):
    encoder = OneHotEncoder(sparse=False, handle_unknown="ignore")
    return encoder.fit_transform(data).tolist()
