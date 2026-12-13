import pytest
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

CASES = [
    ("probability.classical", {"favorable": 2, "total": 5}),
    ("probability.complement", {"p": "2/5"}),
    ("probability.union", {"p_a": "1/2", "p_b": "1/3", "p_intersection": "1/6"}),
    ("probability.independent_product", {"p_a": "1/2", "p_b": "1/3", "independent": True}),
    ("probability.conditional", {"p_intersection": "1/6", "p_b": "1/2"}),
    ("sequences.arithmetic", {"first": 2, "difference": 3, "n": 5}),
    ("sequences.geometric", {"first": 2, "ratio": 3, "n": 4}),
]

@pytest.mark.parametrize("operation,data", CASES)
def test_batch5_operations_verify(operation, data):
    output = solve_math_request({"operation": operation, "data": data})
    assert output.get("status") == "solved", output
    checked = verify_math_result(operation, data, output)
    assert checked.status == "pass", checked.to_dict()

@pytest.mark.parametrize("operation,data,field,bad", [
    ("probability.classical", {"favorable": 2, "total": 5}, "exact", "3/5"),
    ("probability.union", {"p_a": "1/2", "p_b": "1/3", "p_intersection": "1/6"}, "exact", "1/2"),
    ("probability.conditional", {"p_intersection": "1/6", "p_b": "1/2"}, "exact", "9"),
    ("sequences.arithmetic", {"first": 2, "difference": 3, "n": 5}, "nth_term", "99"),
    ("sequences.geometric", {"first": 2, "ratio": 3, "n": 4}, "sum_first_n", "99"),
])
def test_batch5_rejects_wrong_results(operation, data, field, bad):
    output = solve_math_request({"operation": operation, "data": data})
    output["result"][field] = bad
    checked = verify_math_result(operation, data, output)
    assert checked.status == "fail", checked.to_dict()

def test_batch5_probability_domain_failure_is_not_pass():
    data = {"p": "3/2"}
    output = solve_math_request({"operation": "probability.complement", "data": data})
    checked = verify_math_result("probability.complement", data, output)
    assert checked.status != "pass"
