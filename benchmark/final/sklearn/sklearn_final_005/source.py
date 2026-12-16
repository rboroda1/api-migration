from sklearn.cluster import FeatureAgglomeration

def solve(data):
    model = FeatureAgglomeration(n_clusters=2, affinity="manhattan", linkage="complete")
    return model.fit_transform(data).tolist()
