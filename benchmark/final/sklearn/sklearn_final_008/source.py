from sklearn.calibration import CalibratedClassifierCV
from sklearn.tree import DecisionTreeClassifier

def solve(data):
    tree = DecisionTreeClassifier(max_depth=2, random_state=0)
    model = CalibratedClassifierCV(base_estimator=tree, cv=2)
    model.fit(data, [0,0,0,0,1,1,1,1])
    return model.predict(data).tolist()
