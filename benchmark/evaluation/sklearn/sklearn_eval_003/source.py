import numpy as np
from sklearn.cluster import AgglomerativeClustering

def solve(data):
    clusterer = AgglomerativeClustering(n_clusters=2, affinity="manhattan", linkage="average")
    labels = clusterer.fit_predict(data)
    return np.equal.outer(labels, labels)
