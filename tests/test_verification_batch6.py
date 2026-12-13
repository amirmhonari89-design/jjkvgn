import pytest
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

CASES = [
    ("algebra.polynomial.simplify", {"expression":"x^2+2x+x^2"}),
    ("algebra.polynomial.evaluate", {"expression":"x^2+1","at":3}),
    ("algebra.polynomial.derivative", {"expression":"3x^2+2x"}),
    ("calculus.polynomial.integral", {"expression":"2x+1"}),
    ("calculus.polynomial.definite_integral", {"expression":"2x","lower":0,"upper":2}),
    ("linear_algebra.determinant", {"matrix":[[2,1],[1,-1]]}),
    ("linear_algebra.inverse", {"matrix":[[1,2],[3,4]]}),
    ("linear_algebra.solve_system", {"matrix":[[2,1],[1,-1]],"vector":[5,1]}),
    ("complex.add", {"a":{"real":1,"imaginary":2},"b":{"real":3,"imaginary":-1}}),
    ("complex.subtract", {"a":{"real":1,"imaginary":2},"b":{"real":3,"imaginary":-1}}),
    ("complex.multiply", {"a":{"real":1,"imaginary":2},"b":{"real":3,"imaginary":-1}}),
    ("complex.divide", {"a":{"real":1,"imaginary":2},"b":{"real":3,"imaginary":-1}}),
    ("complex.conjugate", {"value":{"real":1,"imaginary":2}}),
    ("complex.power_integer", {"value":{"real":1,"imaginary":2},"exponent":3}),
    ("trigonometry.special_angle", {"function":"sin","angle_degrees":30}),
]

@pytest.mark.parametrize("operation,data", CASES)
def test_batch6_operations_verify(operation, data):
    output = solve_math_request({"operation":operation,"data":data})
    assert output.get("status") == "solved", output
    checked = verify_math_result(operation, data, output)
    assert checked.status == "pass", checked.to_dict()

@pytest.mark.parametrize("operation,data,field,bad", [
    ("complex.add", {"a":{"real":1,"imaginary":2},"b":{"real":3,"imaginary":-1}}, "real", "99"),
    ("linear_algebra.determinant", {"matrix":[[2,1],[1,-1]]}, "exact", "99"),
    ("algebra.polynomial.derivative", {"expression":"3x^2+2x"}, "exact", "99"),
    ("calculus.polynomial.definite_integral", {"expression":"2x","lower":0,"upper":2}, "exact", "99"),
    ("trigonometry.special_angle", {"function":"sin","angle_degrees":30}, "exact", "1"),
])
def test_batch6_rejects_wrong_results(operation,data,field,bad):
    output = solve_math_request({"operation":operation,"data":data})
    output["result"][field] = bad
    assert verify_math_result(operation,data,output).status == "fail"

def test_batch6_rejects_wrong_inverse():
    data = {"matrix":[[1,2],[3,4]]}
    output = solve_math_request({"operation":"linear_algebra.inverse","data":data})
    output["result"]["exact"][0][0] = "99"
    assert verify_math_result("linear_algebra.inverse",data,output).status == "fail"

def test_batch6_rejects_wrong_system_solution():
    data = {"matrix":[[2,1],[1,-1]],"vector":[5,1]}
    output = solve_math_request({"operation":"linear_algebra.solve_system","data":data})
    output["result"]["solution"][0] = "99"
    assert verify_math_result("linear_algebra.solve_system",data,output).status == "fail"

def test_batch6_rejects_wrong_complex_power():
    data = {"value":{"real":1,"imaginary":2},"exponent":3}
    output = solve_math_request({"operation":"complex.power_integer","data":data})
    output["result"]["imaginary"] = "99"
    assert verify_math_result("complex.power_integer",data,output).status == "fail"

def test_batch11_polynomial_equation_is_independently_verified():
    data = {"equation":"x^2-5x+6=0"}
    output = solve_math_request({"operation":"algebra.polynomial.solve","data":data})
    assert verify_math_result("algebra.polynomial.solve",data,output).status == "pass"

def test_batch11_complex_modulus_is_independently_verified():
    data = {"value":{"real":1,"imaginary":2}}
    output = solve_math_request({"operation":"complex.modulus","data":data})
    assert verify_math_result("complex.modulus",data,output).status == "pass"
