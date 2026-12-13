from sklearn.preprocessing import OneHotEncoder


def encode(data):
    encoder = OneHotEncoder(sparse=False)
    return encoder.fit_transform(data)
