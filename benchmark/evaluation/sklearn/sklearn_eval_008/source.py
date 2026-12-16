from sklearn.ensemble import AdaBoostRegressor
from sklearn.tree import DecisionTreeRegressor

def solve(data):
    tree = DecisionTreeRegressor(max_depth=2, random_state=0)
    model = AdaBoostRegressor(base_estimator=tree, n_estimators=3, random_state=0)
    model.fit(data, [0.0, 1.0, 2.0, 3.0, 8.0, 9.0, 10.0, 11.0])
    return model.predict(data).tolist()
