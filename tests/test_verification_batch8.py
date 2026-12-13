import pytest
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

CASES = [
    ("number_theory.modular_power", {"base":7,"exponent":128,"modulus":13}),
    ("number_theory.modular_inverse", {"value":3,"modulus":11}),
    ("number_theory.chinese_remainder", {"remainders":[2,3,2],"moduli":[3,5,7]}),
    ("number_theory.chinese_remainder_general", {"remainders":[2,6],"moduli":[4,8]}),
    ("number_theory.divisors", {"value":12}),
    ("number_theory.euler_totient", {"n":36}),
    ("number_theory.mobius", {"n":30}),
    ("number_theory.miller_rabin_64", {"n":18446744073709551557}),
    ("combinatorics.integer_partitions", {"n":10}),
    ("graph.dijkstra", {"nodes":["A","B","C"],"edges":[["A","B",1],["B","C",2],["A","C",5]],"start":"A","goal":"C"}),
    ("graph.minimum_spanning_tree", {"nodes":["A","B","C"],"edges":[["A","B",2],["B","C",3],["A","C",10]]}),
    ("graph.topological_sort", {"nodes":["A","B","C"],"edges":[["A","C",1],["B","C",1]]}),
    ("graph.strongly_connected_components", {"nodes":["A","B","C","D"],"edges":[["A","B",1],["B","A",1],["B","C",1],["C","D",1],["D","C",1]]}),
    ("graph.maximum_flow", {"nodes":["s","a","b","t"],"edges":[["s","a",3],["s","b",2],["a","b",1],["a","t",2],["b","t",3]],"source":"s","sink":"t"}),
    ("discrete.shortest_path", {"nodes":["A","B","C"],"edges":[["A","B",2],["B","C",3],["A","C",10]],"start":"A","goal":"C"}),
    ("geometry.polygon_area", {"vertices":[[0,0],[4,0],[4,3],[0,3]]}),
    ("geometry.point_in_polygon", {"vertices":[[0,0],[4,0],[4,4],[0,4]],"point":[2,2]}),
    ("geometry.triangle_classify", {"sides":[3,4,5]}),
]

@pytest.mark.parametrize("operation,data", CASES)
def test_batch8_operations_verify(operation, data):
    output = solve_math_request({"operation":operation,"data":data})
    assert output.get("status") == "solved", output
    checked = verify_math_result(operation,data,output)
    assert checked.status == "pass", checked.to_dict()

@pytest.mark.parametrize("operation,data,field,bad", [
    ("number_theory.modular_power", {"base":7,"exponent":128,"modulus":13}, "value", "8"),
    ("number_theory.divisors", {"value":12}, "count", 99),
    ("number_theory.euler_totient", {"n":36}, "phi", 99),
    ("combinatorics.integer_partitions", {"n":10}, "partition_count", "99"),
    ("geometry.polygon_area", {"vertices":[[0,0],[4,0],[4,3],[0,3]]}, "area_exact", "99"),
    ("geometry.triangle_classify", {"sides":[3,4,5]}, "angle_classification", "acute"),
])
def test_batch8_rejects_wrong_results(operation,data,field,bad):
    output = solve_math_request({"operation":operation,"data":data})
    output["result"][field] = bad
    assert verify_math_result(operation,data,output).status == "fail"

def test_batch8_rejects_wrong_mst():
    data = {"nodes":["A","B","C"],"edges":[["A","B",2],["B","C",3],["A","C",10]]}
    output = solve_math_request({"operation":"graph.minimum_spanning_tree","data":data})
    output["result"]["total_weight"] = "99"
    assert verify_math_result("graph.minimum_spanning_tree",data,output).status == "fail"

def test_batch8_rejects_wrong_flow_certificate():
    data = {"nodes":["s","a","b","t"],"edges":[["s","a",3],["s","b",2],["a","b",1],["a","t",2],["b","t",3]],"source":"s","sink":"t"}
    output = solve_math_request({"operation":"graph.maximum_flow","data":data})
    output["result"]["max_flow"] = 99
    assert verify_math_result("graph.maximum_flow",data,output).status == "fail"

def test_batch8_generalized_crt_inconsistent_case():
    data = {"remainders":[2,3],"moduli":[4,6]}
    output = solve_math_request({"operation":"number_theory.chinese_remainder_general","data":data})
    checked = verify_math_result("number_theory.chinese_remainder_general",data,output)
    assert checked.status == "pass", checked.to_dict()

def test_batch8_detects_polygon_boundary():
    data = {"vertices":[[0,0],[4,0],[4,4],[0,4]],"point":[4,2]}
    output = solve_math_request({"operation":"geometry.point_in_polygon","data":data})
    checked = verify_math_result("geometry.point_in_polygon",data,output)
    assert checked.status == "pass", checked.to_dict()
