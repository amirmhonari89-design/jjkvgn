import pytest
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

CASES = [
    ("combinatorics.factorial", {"n": 6}),
    ("combinatorics.permutation", {"n": 5, "r": 2}),
    ("combinatorics.combination", {"n": 5, "r": 2}),
    ("vectors.magnitude", {"a": [3, 4]}),
    ("vectors.add", {"a": [1, 2], "b": [3, 4]}),
    ("vectors.subtract", {"a": [5, 7], "b": [2, 3]}),
    ("vectors.dot", {"a": [1, 2, 3], "b": [4, 5, 6]}),
    ("vectors.cross", {"a": [1, 2], "b": [3, 4]}),
    ("vectors.cross", {"a": [1, 0, 0], "b": [0, 1, 0]}),
    ("coordinate_geometry.midpoint", {"point1": [0, 0], "point2": [2, 4]}),
    ("coordinate_geometry.distance", {"point1": [0, 0], "point2": [3, 4]}),
    ("coordinate_geometry.slope", {"point1": [1, 2], "point2": [3, 6]}),
    ("coordinate_geometry.slope", {"point1": [2, 1], "point2": [2, 9]}),
]

@pytest.mark.parametrize("operation,data", CASES)
def test_batch2_operations_verify(operation, data):
    output = solve_math_request({"operation": operation, "data": data})
    assert output.get("status") == "solved", output
    checked = verify_math_result(operation, data, output)
    assert checked.status == "pass", checked.to_dict()

def test_batch2_detects_wrong_vector():
    data = {"a": [1, 2], "b": [3, 4]}
    output = solve_math_request({"operation": "vectors.add", "data": data})
    output["result"]["exact"][0] = "99"
    assert verify_math_result("vectors.add", data, output).status == "fail"

def test_batch2_detects_wrong_slope():
    data = {"point1": [1, 2], "point2": [3, 6]}
    output = solve_math_request({"operation": "coordinate_geometry.slope", "data": data})
    output["result"]["slope"] = "9"
    assert verify_math_result("coordinate_geometry.slope", data, output).status == "fail"

def test_batch2_detects_wrong_combinatorics():
    data = {"n": 5, "r": 2}
    output = solve_math_request({"operation": "combinatorics.combination", "data": data})
    output["result"]["exact"] = "99"
    assert verify_math_result("combinatorics.combination", data, output).status == "fail"
