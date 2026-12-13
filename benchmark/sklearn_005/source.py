from sklearn.preprocessing import OneHotEncoder

def encode(data):
    encoder = OneHotEncoder()
    encoder.fit(data)
    return encoder.get_feature_names()
