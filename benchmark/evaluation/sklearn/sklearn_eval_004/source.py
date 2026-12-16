import numpy as np
from sklearn.cluster import FeatureAgglomeration

def solve(data):
    model = FeatureAgglomeration(n_clusters=2, affinity="manhattan", linkage="average")
    return model.fit_transform(data)
