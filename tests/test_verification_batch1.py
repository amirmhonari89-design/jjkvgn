import pytest
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

CASES = [
    ("arithmetic.sqrt", {"value": 144}),
    ("fraction.simplify", {"numerator": 12, "denominator": 18}),
    ("percentage.of", {"percent": "15", "value": "240"}),
    ("percentage.change", {"old": 80, "new": 100}),
    ("ratio.simplify", {"values": [2, 4, 6]}),
    ("ratio.split", {"total": 120, "values": [2, 3, 5]}),
    ("number_theory.gcd", {"values": [12, 18, 30]}),
    ("number_theory.lcm", {"values": [4, 6, 8]}),
]

@pytest.mark.parametrize("operation,data", CASES)
def test_batch1_operations_verify(operation, data):
    output = solve_math_request({"operation": operation, "data": data})
    assert output.get("status") == "solved", output
    check = verify_math_result(operation, data, output)
    assert check.status == "pass", check.to_dict()

@pytest.mark.parametrize("operation,data,field,bad", [
    ("percentage.of", {"percent": 15, "value": 240}, "exact", "37"),
    ("arithmetic.sqrt", {"value": 144}, "exact", "13"),
    ("fraction.simplify", {"numerator": 12, "denominator": 18}, "denominator", 4),
])
def test_batch1_rejects_wrong_result(operation, data, field, bad):
    output = solve_math_request({"operation": operation, "data": data})
    output["result"][field] = bad
    assert verify_math_result(operation, data, output).status == "fail"

def test_batch1_verifies_irrational_square_root_in_solver_notation():
    data = {"value": 2}
    output = solve_math_request({"operation": "arithmetic.sqrt", "data": data})
    assert output["status"] == "solved"
    assert output["result"]["exact"] == "√(2)"
    assert verify_math_result("arithmetic.sqrt", data, output).status == "pass"
    tampered = {**output, "result": {**output["result"], "exact": "?(2)"}}
    assert verify_math_result("arithmetic.sqrt", data, tampered).status == "fail"


def test_batch1_rejects_wrong_factorization_of_ratio_shares():
    data = {"total": 120, "values": [2, 3, 5]}
    output = solve_math_request({"operation": "ratio.split", "data": data})
    output["result"]["exact_shares"][0] = "25"
    assert verify_math_result("ratio.split", data, output).status == "fail"

def test_is_prime_verifier_recomputes_and_rejects_tampering():
    data = {"value": 97}
    output = solve_math_request({
        "operation": "number_theory.is_prime",
        "data": data,
    })
    assert output.get("status") == "solved"
    assert verify_math_result("number_theory.is_prime", data, output).status == "pass"
    tampered = dict(output)
    tampered["result"] = dict(output["result"])
    tampered["result"]["is_prime"] = False
    assert verify_math_result("number_theory.is_prime", data, tampered).status == "fail"
