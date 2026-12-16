from sklearn.cluster import AgglomerativeClustering
import numpy as np

def solve(data):
    model = AgglomerativeClustering(n_clusters=2, affinity="manhattan", linkage="complete")
    labels = model.fit_predict(data)
    return np.equal.outer(labels, labels).tolist()
