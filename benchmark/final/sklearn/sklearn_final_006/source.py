from sklearn.cluster import KMeans
import numpy as np

def solve(data):
    model = KMeans(n_clusters=2, algorithm="full", random_state=0, n_init=5)
    labels = model.fit_predict(data)
    return np.equal.outer(labels, labels).tolist()
