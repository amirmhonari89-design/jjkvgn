import pytest
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

CASES = [
    ("statistics.describe", {"values":[1,2,2,4]}),
    ("geometry.area", {"shape":"circle","dimensions":{"radius":2}}),
    ("geometry.area", {"shape":"triangle","dimensions":{"a":3,"b":4,"c":5}}),
    ("geometry.perimeter", {"shape":"rectangle","dimensions":{"length":5,"width":3}}),
    ("geometry.volume", {"shape":"cube","dimensions":{"side":3}}),
    ("geometry.surface_area", {"shape":"sphere","dimensions":{"radius":2}}),
    ("algebra.inequality.solve", {"inequality":"x^2-4>0"}),
]

@pytest.mark.parametrize("operation,data", CASES)
def test_batch7_operations_verify(operation,data):
    output = solve_math_request({"operation":operation,"data":data})
    assert output.get("status") == "solved", output
    checked = verify_math_result(operation,data,output)
    assert checked.status == "pass", checked.to_dict()

def test_batch7_single_value_statistics():
    data = {"values":[7]}
    output = solve_math_request({"operation":"statistics.describe","data":data})
    checked = verify_math_result("statistics.describe",data,output)
    assert checked.status == "pass", checked.to_dict()

def test_batch7_detects_wrong_statistics_mean():
    data = {"values":[1,2,2,4]}
    output = solve_math_request({"operation":"statistics.describe","data":data})
    output["result"]["mean"] = "99"
    assert verify_math_result("statistics.describe",data,output).status == "fail"

def test_batch7_detects_wrong_circle_area():
    data = {"shape":"circle","dimensions":{"radius":2}}
    output = solve_math_request({"operation":"geometry.area","data":data})
    output["result"]["exact"] = "99" + chr(0x03C0)
    assert verify_math_result("geometry.area",data,output).status == "fail"

def test_batch7_detects_wrong_inequality_endpoint():
    data = {"inequality":"x^2-4>0"}
    output = solve_math_request({"operation":"algebra.inequality.solve","data":data})
    output["result"]["intervals"][0]["upper_inclusive"] = True
    assert verify_math_result("algebra.inequality.solve",data,output).status == "fail"
