from sklearn.ensemble import AdaBoostClassifier
from sklearn.tree import DecisionTreeClassifier

def solve(data):
    tree = DecisionTreeClassifier(max_depth=2, random_state=0)
    model = AdaBoostClassifier(base_estimator=tree, n_estimators=3, random_state=0)
    model.fit(data, [0, 0, 0, 0, 1, 1, 1, 1])
    return model.predict(data).tolist()
