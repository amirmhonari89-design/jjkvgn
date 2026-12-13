import pytest
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

CASES = [
("symbolic.apart",{"expression":"1/(x*(x+1))"}),
("linear_algebra.characteristic_polynomial",{"matrix":[[1,2],[3,4]],"variable":"l"}),
("linear_algebra.diagonalize",{"matrix":[[1,0],[0,2]]}),
("linear_algebra.eigenvalues",{"matrix":[[1,0],[0,2]]}),
("linear_algebra.eigenvectors",{"matrix":[[2,0],[0,3]]}),
("linear_algebra.nullspace",{"matrix":[[1,2,3],[2,4,6]]}),
("linear_algebra.rank",{"matrix":[[1,2,3],[2,4,6]]}),
("linear_algebra.rref",{"matrix":[[1,2,3],[2,4,6]]}),
("linear_algebra.trace",{"matrix":[[1,2],[3,4]]}),
("multivariable.gradient",{"expression":"x**2*y+sin(x*y)","variables":["x","y"]}),
("multivariable.hessian",{"expression":"x**2*y+y**3","variables":["x","y"]}),
("multivariable.laplacian",{"expression":"x**2+y**2","variables":["x","y"]}),
("multivariable.jacobian",{"expressions":["x**2+y","x*y"],"variables":["x","y"]}),
("multivariable.divergence",{"components":["x**2","y**2"],"variables":["x","y"]}),
("multivariable.curl",{"components":["-y","x","0"],"variables":["x","y","z"]}),
("multivariable.double_integral",{"expression":"x+y","variables":["x","y"],"bounds":[[0,1],[0,1]]}),
("school.evaluate_function",{"expression":"x**2+y","substitutions":{"x":2,"y":3}}),
("school.function_domain",{"expression":"1/(x-2)","variable":"x"}),
("school.function_range",{"expression":"x**2","variable":"x","domain":[-3,3]}),
("school.solve_inequality",{"inequality":"x**2-4>=0","variable":"x"}),
("school.solve_system",{"equations":["x+y=3","x-y=1"],"variables":["x","y"]}),
("probability.distribution_summary",{"distribution":"normal","parameters":{"mean":0,"standard_deviation":1},"at":0}),
("optimization.stationary_points",{"expression":"x**3-3*x","variable":"x"}),
("optimization.maximize_interval",{"expression":"-(x-2)**2+4","variable":"x","lower":0,"upper":4}),
("optimization.minimize_interval",{"expression":"(x-2)**2","variable":"x","lower":0,"upper":5}),
]

@pytest.mark.parametrize("op,data", CASES)
def test_batch9_positive(op,data):
    out=solve_math_request({"operation":op,"data":data})
    assert out.get("status")=="solved",out
    verdict=verify_math_result(op,data,out)
    assert verdict.status=="pass",verdict.to_dict()

MUTATIONS=[
("linear_algebra.trace",{"matrix":[[1,2],[3,4]]},"exact","999"),
("linear_algebra.rank",{"matrix":[[1,2,3],[2,4,6]]},"rank",3),
("multivariable.gradient",{"expression":"x**2+y**2","variables":["x","y"]},"components",["999","999"]),
("school.function_domain",{"expression":"1/(x-2)","variable":"x"},"solution_set","Reals"),
("school.function_range",{"expression":"x**2","variable":"x","domain":[-3,3]},"solution_set","Reals"),
("school.solve_inequality",{"inequality":"x**2-4>=0","variable":"x"},"solution_set","Reals"),
("school.solve_system",{"equations":["x+y=3","x-y=1"],"variables":["x","y"]},"solution_count",99),
("probability.distribution_summary",{"distribution":"normal","parameters":{"mean":0,"standard_deviation":1},"at":0},"variance","99"),
("optimization.stationary_points",{"expression":"x**3-3*x","variable":"x"},"solution_set","{0}"),
("optimization.maximize_interval",{"expression":"-(x-2)**2+4","variable":"x","lower":0,"upper":4},"value","999"),
("symbolic.apart",{"expression":"1/(x*(x+1))"},"exact","x+100"),
]

@pytest.mark.parametrize("op,data,field,bad", MUTATIONS)
def test_batch9_rejects_tampering(op,data,field,bad):
    out=solve_math_request({"operation":op,"data":data})
    assert out.get("status")=="solved",out
    out["result"][field]=bad
    verdict=verify_math_result(op,data,out)
    assert verdict.status=="fail",verdict.to_dict()
