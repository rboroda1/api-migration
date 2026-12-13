from sklearn.ensemble import BaggingClassifier
from sklearn.tree import DecisionTreeClassifier

def encode(data):
    estimator = DecisionTreeClassifier(max_depth=2, random_state=0)
    model = BaggingClassifier(base_estimator=estimator, n_estimators=5, random_state=0)
    model.fit(data, [0, 0, 1, 1])
    return model.predict(data)
