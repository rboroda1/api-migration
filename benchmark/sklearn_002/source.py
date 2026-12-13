import numpy as np
from sklearn.cluster import AgglomerativeClustering

def encode(data):
    model = AgglomerativeClustering(n_clusters=2, affinity="manhattan", linkage="complete")
    labels = model.fit_predict(data)
    return np.equal.outer(labels, labels)
