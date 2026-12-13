from sklearn.ensemble import BaggingRegressor
from sklearn.tree import DecisionTreeRegressor

def encode(data):
    estimator = DecisionTreeRegressor(max_depth=2, random_state=0)
    model = BaggingRegressor(base_estimator=estimator, n_estimators=5, random_state=0)
    model.fit(data, [0.0, 1.0, 4.0, 5.0])
    return model.predict(data)
