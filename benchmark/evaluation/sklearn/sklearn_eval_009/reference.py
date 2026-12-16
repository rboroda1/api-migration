import numpy as np
from sklearn.cluster import KMeans

def solve(data):
    model = KMeans(n_clusters=2, algorithm="lloyd", random_state=0, n_init=5)
    labels = model.fit_predict(data)
    return np.equal.outer(labels, labels).tolist()
