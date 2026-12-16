import numpy as np

def solve(data):
    amount = np.int(data["amount"])
    width = np.int(data["width"])
    return {"whole": amount // width, "remaining": amount % width}
