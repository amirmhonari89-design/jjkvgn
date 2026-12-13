"""Reviewed semantic input contracts beyond required/optional key checks.

Only explicit, source-reviewed rules are marked implemented. Operations without
a rule remain NOT_IMPLEMENTED. This module validates input admissibility; it
does not claim the solver result is mathematically correct.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import gcd
from typing import Any
import re

from .contracts import get_operation_contract, load_operation_contract_registry


@dataclass(frozen=True)
class SemanticValidation:
    status: str
    errors: tuple[str, ...] = ()
    checks: tuple[str, ...] = ()


def _exact(value: Any) -> Fraction | None:
    if isinstance(value, bool) or isinstance(value, float) or value is None:
        return None
    if isinstance(value, int):
        return Fraction(value)
    if not isinstance(value, str) or len(value) > 120:
        return None
    text = value.strip()
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:/[+-]?\d+)?", text):
        return None
    try:
        if "/" in text:
            numerator, denominator = text.split("/", 1)
            if int(denominator) == 0:
                return None
            return Fraction(int(numerator), int(denominator))
        return Fraction(Decimal(text))
    except (ValueError, ArithmeticError):
        return None


def _integer(value: Any) -> int | None:
    number = _exact(value)
    return number.numerator if number is not None and number.denominator == 1 else None


# These rules were checked against the corresponding operation guards/kernels.
_RULES: dict[str, dict[str, str]] = {
    # Arithmetic / probability / counting
    "arithmetic.sqrt": {"value": "nonnegative_number"},
    "percentage.of": {"percent": "number", "value": "number"},
    "percentage.change": {"old": "nonzero_number", "new": "number"},
    "fraction.simplify": {"numerator": "integer", "denominator": "nonzero_integer"},
    "combinatorics.factorial": {"n": "integer_0_1000"},
    "combinatorics.permutation": {"n": "integer_0_1000", "r": "integer_0_1000"},
    "combinatorics.combination": {"n": "integer_0_1000", "r": "integer_0_1000"},
    "combinatorics.integer_partitions": {"n": "integer_0_500"},
    "probability.classical": {"favorable": "integer_nonnegative", "total": "integer_positive"},
    "probability.complement": {"p": "probability"},
    "probability.union": {"p_a": "probability", "p_b": "probability", "p_intersection": "probability"},
    "probability.independent_product": {"p_a": "probability", "p_b": "probability", "independent": "true"},
    "probability.conditional": {"p_intersection": "probability", "p_b": "probability_positive"},
    "ratio.simplify": {"values": "nonnegative_list_2_20"},
    "ratio.split": {"values": "nonnegative_list_2_20", "total": "nonnegative_number"},
    "statistics.describe": {"values": "number_list_1_1000"},

    # Number theory: exact bounds taken from phase D/E kernels.
    "number_theory.gcd": {"values": "integer_list_2_100"},
    "number_theory.lcm": {"values": "integer_list_2_100"},
    "number_theory.is_prime": {"value": "integer_0_1e12"},
    "number_theory.factorize": {"value": "integer_1_1e10"},
    "number_theory.divisors": {"value": "integer_1_1e12"},
    "number_theory.euler_totient": {"n": "integer_1_1e12"},
    "number_theory.mobius": {"n": "integer_1_1e12"},
    "number_theory.miller_rabin_64": {"n": "integer_0_2p64_minus_1"},
    "number_theory.modular_power": {
        "base": "integer_signed_1e100", "exponent": "integer_0_1e7", "modulus": "integer_1_1e100"
    },
    "number_theory.modular_inverse": {"value": "integer_signed_1e100", "modulus": "integer_2_1e100"},
    "number_theory.chinese_remainder": {
        "remainders": "integer_list_2_8_signed_1e20", "moduli": "integer_list_2_8_2_1e20"
    },
    "number_theory.chinese_remainder_general": {
        "remainders": "integer_list_1_16_signed_1e18", "moduli": "integer_list_1_16_1_1e18"
    },

    # Sequences, vectors and coordinate geometry
    "sequences.arithmetic": {"first": "number", "difference": "number", "n": "integer_1_1e6"},
    "sequences.geometric": {"first": "number", "ratio": "number", "n": "integer_1_500"},
    "vectors.add": {"a": "number_list_2_3", "b": "number_list_2_3"},
    "vectors.subtract": {"a": "number_list_2_3", "b": "number_list_2_3"},
    "vectors.dot": {"a": "number_list_2_3", "b": "number_list_2_3"},
    "vectors.cross": {"a": "number_list_2_3", "b": "number_list_2_3"},
    "vectors.magnitude": {"a": "number_list_2_3"},
    "coordinate_geometry.distance": {"point1": "number_list_exact_2", "point2": "number_list_exact_2"},
    "coordinate_geometry.midpoint": {"point1": "number_list_exact_2", "point2": "number_list_exact_2"},
    "coordinate_geometry.slope": {"point1": "number_list_exact_2", "point2": "number_list_exact_2"},

    # Statistics requiring aligned finite sample vectors
    "statistics.correlation": {"x": "number_list_2_1000", "y": "number_list_2_1000"},
    "statistics.covariance": {"x": "number_list_2_1000", "y": "number_list_2_1000"},
    "statistics.linear_regression": {"x": "number_list_2_1000", "y": "number_list_2_1000"},

    # Phase E graph contract: nodes and edges are bounded, references resolved.
    "graph.topological_sort": {"nodes": "node_list_1_100_any", "edges": "graph_edges_500"},
    "graph.strongly_connected_components": {"nodes": "node_list_1_100_any", "edges": "graph_edges_500"},
    "graph.maximum_flow": {"nodes": "node_list_1_100_any", "edges": "graph_edges_500"},
    # Phase D graph contract uses string IDs and at most 60 nodes/240 edges.
    "graph.dijkstra": {"nodes": "string_list_1_60", "edges": "graph_edges_240"},
    "graph.minimum_spanning_tree": {"nodes": "string_list_1_60", "edges": "graph_edges_240"},
    "discrete.shortest_path": {"nodes": "string_list_1_60", "edges": "weighted_or_unweighted_graph_edges_240"},

    # Geometry: exact positive dimensions and bounded simple-polygon inputs.
    "geometry.area": {"shape": "shape_name", "dimensions": "positive_dimension_map"},
    "geometry.perimeter": {"shape": "shape_name", "dimensions": "positive_dimension_map"},
    "geometry.volume": {"shape": "shape_name", "dimensions": "positive_dimension_map"},
    "geometry.surface_area": {"shape": "shape_name", "dimensions": "positive_dimension_map"},
    "geometry.polygon_area": {"vertices": "point_list_3_150"},
    "geometry.point_in_polygon": {"vertices": "point_list_3_150", "point": "number_list_exact_2"},
    "geometry.triangle_classify": {"sides": "positive_list_exact_3"},

    # Statistical summaries and intervals with explicit domains.
    "statistics.mean_t_interval": {
        "sample_mean": "number", "sample_standard_deviation": "nonnegative_number",
        "sample_size": "integer_2_1e7", "confidence": "confidence_90_95_99"
    },
    "statistics.one_sample_t_test": {
        "sample_mean": "number", "hypothesized_mean": "number",
        "sample_standard_deviation": "positive_number", "sample_size": "integer_2_1e7",
        "alternative": "alternative_hypothesis"
    },
    "statistics.welch_t_test": {
        "sample_a": "number_list_2_2000", "sample_b": "number_list_2_2000",
        "alternative": "alternative_hypothesis"
    },
    "statistics.mean_z_interval": {
        "sample_mean": "number", "population_sigma": "positive_number",
        "sample_size": "integer_1_1e7", "confidence": "confidence_90_95_99"
    },
    "statistics.one_sample_z_test": {
        "sample_mean": "number", "hypothesized_mean": "number",
        "population_sigma": "positive_number", "sample_size": "integer_1_1e7",
        "alternative": "alternative_hypothesis"
    },
    "statistics.proportion_wilson_interval": {
        "sample_size": "integer_1_1e7", "successes": "integer_nonnegative",
        "confidence": "confidence_90_95_99"
    },
}


def _list_error(value: Any, rule: str, field: str) -> str | None:
    if rule == "nonnegative_list_2_20":
        minimum, maximum = 2, 20
    elif rule == "integer_list_2_100":
        minimum, maximum = 2, 100
    elif rule == "integer_list_2_8_signed_1e20":
        minimum, maximum = 2, 8
    elif rule == "integer_list_2_8_2_1e20":
        minimum, maximum = 2, 8
    elif rule == "integer_list_1_16_signed_1e18":
        minimum, maximum = 1, 16
    elif rule == "integer_list_1_16_1_1e18":
        minimum, maximum = 1, 16
    elif rule == "number_list_1_1000":
        minimum, maximum = 1, 1000
    elif rule == "number_list_2_1000":
        minimum, maximum = 2, 1000
    elif rule == "number_list_2_2000":
        minimum, maximum = 2, 2000
    elif rule == "number_list_2_3":
        minimum, maximum = 2, 3
    elif rule == "number_list_exact_2":
        minimum = maximum = 2
    elif rule == "positive_list_exact_3":
        minimum = maximum = 3
    elif rule == "point_list_3_150":
        minimum, maximum = 3, 150
    else:
        return None
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        return field + f":must_be_list_{minimum}_{maximum}"
    if rule == "point_list_3_150":
        for index, point in enumerate(value):
            if not isinstance(point, list) or len(point) != 2 or any(_exact(v) is None for v in point):
                return field + f"[{index}]:must_be_numeric_coordinate_pair"
        return None
    integer_rule = rule.startswith("integer")
    for index, item in enumerate(value):
        number = _integer(item) if integer_rule else _exact(item)
        if number is None:
            return field + f"[{index}]:" + ("must_be_exact_integer" if integer_rule else "must_be_exact_number")
        if rule in {"nonnegative_list_2_20", "positive_list_exact_3"} and number < 0:
            return field + f"[{index}]:must_be_nonnegative"
        if rule == "positive_list_exact_3" and number <= 0:
            return field + f"[{index}]:must_be_positive"
        if rule == "nonnegative_list_2_20" and number < 0:
            return field + f"[{index}]:must_be_nonnegative"
        if rule == "integer_list_2_8_signed_1e20" and abs(number) > 10**20:
            return field + f"[{index}]:out_of_range"
        if rule == "integer_list_2_8_2_1e20" and not 2 <= number <= 10**20:
            return field + f"[{index}]:out_of_range"
        if rule == "integer_list_1_16_signed_1e18" and abs(number) > 10**18:
            return field + f"[{index}]:out_of_range"
        if rule == "integer_list_1_16_1_1e18" and not 1 <= number <= 10**18:
            return field + f"[{index}]:out_of_range"
    return None


def _field_error(value: Any, rule: str, field: str) -> str | None:
    if rule == "true":
        return None if value is True else field + ":must_be_true_boolean"
    if rule == "shape_name":
        return None if isinstance(value, str) and value in {"square","rectangle","circle","triangle","trapezoid","parallelogram","rhombus","cube","cuboid","cylinder","sphere","cone"} else field + ":unsupported_shape"
    if rule == "positive_dimension_map":
        if not isinstance(value, dict):
            return field + ":must_be_object"
        if any(not isinstance(key,str) or _exact(item) is None or _exact(item) <= 0 for key,item in value.items()):
            return field + ":all_dimensions_must_be_positive_exact_numbers"
        return None
    if rule == "alternative_hypothesis":
        return None if isinstance(value,str) and value in {"two-sided", "greater", "less"} else field + ":invalid_alternative"
    if rule == "confidence_90_95_99":
        number = _exact(value)
        return None if number in {Fraction(9,10),Fraction(19,20),Fraction(99,100)} else field + ":invalid_confidence"
    if rule.startswith(("integer_list_", "number_list_")) or rule in {"number_list_exact_2","positive_list_exact_3","point_list_3_150"}:
        return _list_error(value, rule, field)
    if rule == "integer":
        n = _integer(value)
        return None if n is not None else field + ":must_be_exact_integer"
    if rule in {"nonzero_integer", "integer_0_1000", "integer_nonnegative", "integer_positive",
                "integer_0_500", "integer_0_1e12", "integer_1_1e10", "integer_1_1e12",
                "integer_0_2p64_minus_1", "integer_0_1e7", "integer_1_1e100", "integer_2_1e100",
                "integer_signed_1e100", "integer_1_1e6", "integer_1_500", "integer_2_1e7", "integer_1_1e7"}:
        n = _integer(value)
        if n is None:
            return field + ":must_be_exact_integer"
        limits = {
            "nonzero_integer": (None, None),
            "integer_0_1000": (0,1000), "integer_nonnegative": (0,None), "integer_positive": (1,None),
            "integer_0_500": (0,500), "integer_0_1e12": (0,10**12),
            "integer_1_1e10": (1,10**10), "integer_1_1e12": (1,10**12),
            "integer_0_2p64_minus_1": (0,2**64-1), "integer_0_1e7": (0,10**7),
            "integer_1_1e100": (1,10**100), "integer_2_1e100": (2,10**100),
            "integer_signed_1e100": (-10**100,10**100), "integer_1_1e6": (1,10**6),
            "integer_1_500": (1,500), "integer_2_1e7": (2,10**7),
            "integer_1_1e7": (1,10**7),
        }
        low, high = limits[rule]
        if rule == "nonzero_integer" and n == 0:
            return field + ":must_be_nonzero"
        if low is not None and n < low or high is not None and n > high:
            return field + ":out_of_range"
        return None
    if rule in {"nonnegative_number", "positive_number", "nonzero_number", "probability", "probability_positive", "number"}:
        number = _exact(value)
        if number is None:
            return field + ":must_be_exact_number"
        if rule == "nonnegative_number" and number < 0:
            return field + ":must_be_nonnegative"
        if rule == "positive_number" and number <= 0:
            return field + ":must_be_positive"
        if rule == "nonzero_number" and number == 0:
            return field + ":must_be_nonzero"
        if rule == "probability" and not 0 <= number <= 1:
            return field + ":probability_out_of_range"
        if rule == "probability_positive" and not 0 < number <= 1:
            return field + ":must_be_in_0_1"
        return None
    if rule == "integer_0_1000" or rule == "integer_nonnegative" or rule == "integer_positive":
        n = _integer(value)
        if n is None:
            return field + ":must_be_exact_integer"
        return None
    if rule.endswith("list_2_20") or rule.endswith("list_1_1000"):
        return _list_error(value, rule, field)
    if rule == "node_list_1_100_any":
        if not isinstance(value,list) or not 1 <= len(value) <= 100:
            return field + ":invalid_node_count"
        if any(isinstance(item,bool) or not isinstance(item,(str,int)) or item=="" for item in value):
            return field + ":invalid_node_id"
        if len(set((type(item).__name__,item) for item in value)) != len(value):
            return field + ":duplicate_node_id"
        return None
    if rule in {"string_list_1_100", "string_list_1_60"}:
        maximum = 100 if rule.endswith("100") else 60
        if not isinstance(value,list) or not 1 <= len(value) <= maximum:
            return field + ":invalid_node_count"
        if any(not isinstance(item,str) or not item or len(item)>40 for item in value):
            return field + ":invalid_node_id"
        if len(set(value)) != len(value):
            return field + ":duplicate_node_id"
        return None
    if rule in {"graph_edges_500", "graph_edges_240", "weighted_or_unweighted_graph_edges_240"}:
        maximum = 500 if rule == "graph_edges_500" else 240
        if not isinstance(value,list) or len(value)>maximum:
            return field + ":invalid_edge_count"
        for index,edge in enumerate(value):
            allowed_lengths = {2,3} if rule in {"weighted_or_unweighted_graph_edges_240","graph_edges_500"} else {3}
            if not isinstance(edge,list) or len(edge) not in allowed_lengths:
                return field+f"[{index}]:invalid_edge_shape"
            if any(isinstance(item,bool) or not isinstance(item,(str,int)) or item=="" for item in edge[:2]):
                return field+f"[{index}]:invalid_endpoint"
            if len(edge)==3:
                weight=_exact(edge[2])
                if weight is None or weight<0 or (rule!="weighted_or_unweighted_graph_edges_240" and weight.denominator!=1):
                    return field+f"[{index}]:invalid_weight"
                if rule!="weighted_or_unweighted_graph_edges_240" and weight>10**12:
                    return field+f"[{index}]:weight_out_of_range"
        return None
    if rule.startswith("integer_list_"):
        return _list_error(value,rule,field)
    return field + ":unknown_semantic_rule"


def validate_operation_semantics(operation: str, data: dict[str, Any]) -> SemanticValidation:
    registry=load_operation_contract_registry()["operations"]
    if operation not in registry or not isinstance(data,dict):
        return SemanticValidation("UNAVAILABLE",("operation_or_data_unavailable",))
    contract=get_operation_contract(operation)
    if contract is None:
        return SemanticValidation("UNAVAILABLE",("field_contract_unavailable",))
    allowed=set(contract["required"])|set(contract["optional"])
    if set(contract["required"])-set(data) or set(data)-allowed:
        return SemanticValidation("FAIL",("field_set_mismatch",))
    rule=_RULES.get(operation)
    if rule is None:
        return SemanticValidation("NOT_IMPLEMENTED",(),("semantic_contract_missing",))
    errors=[]
    for field,field_rule in rule.items():
        if field in data:
            issue=_field_error(data[field],field_rule,field)
            if issue:
                errors.append(issue)

    if operation=="probability.classical":
        favorable,total=_integer(data.get("favorable")),_integer(data.get("total"))
        if favorable is not None and total is not None and favorable>total:
            errors.append("favorable_exceeds_total")
    if operation in {"combinatorics.permutation","combinatorics.combination"}:
        n,r=_integer(data.get("n")),_integer(data.get("r"))
        if n is not None and r is not None and r>n:
            errors.append("r_exceeds_n")
    if operation=="probability.union":
        a,b,i=(_exact(data.get(k)) for k in ("p_a","p_b","p_intersection"))
        if None not in (a,b,i) and (i>min(a,b) or a+b-i>1):
            errors.append("inconsistent_probability_events")
    if operation=="probability.conditional":
        i,b=_exact(data.get("p_intersection")),_exact(data.get("p_b"))
        if i is not None and b is not None and i>b:
            errors.append("intersection_exceeds_condition")
    if operation in {"ratio.simplify","ratio.split"}:
        values=data.get("values")
        if isinstance(values,list):
            numbers=[_exact(v) for v in values]
            if numbers and all(v is not None for v in numbers) and sum(numbers,Fraction(0))==0:
                errors.append("ratio_parts_all_zero")
    if operation in {"combinatorics.permutation","combinatorics.combination"}:
        n,r=_integer(data.get("n")),_integer(data.get("r"))
        if n is not None and r is not None and r>n:
            errors.append("r_exceeds_n")
    if operation in {"number_theory.modular_inverse"}:
        value,modulus=_integer(data.get("value")),_integer(data.get("modulus"))
        if value is not None and modulus is not None and gcd(value,modulus)!=1:
            errors.append("modular_inverse_requires_coprime_value")
    if operation in {"number_theory.chinese_remainder","number_theory.chinese_remainder_general"}:
        residues,moduli=data.get("remainders"),data.get("moduli")
        if isinstance(residues,list) and isinstance(moduli,list):
            if len(residues)!=len(moduli):
                errors.append("crt_input_lengths_must_match")
            elif operation=="number_theory.chinese_remainder":
                values=[_integer(v) for v in moduli]
                if all(v is not None for v in values):
                    for i in range(len(values)):
                        if any(gcd(values[i],values[j])!=1 for j in range(i)):
                            errors.append("crt_moduli_must_be_pairwise_coprime")
                            break
    if operation in {"vectors.add","vectors.subtract","vectors.dot","vectors.cross"}:
        a,b=data.get("a"),data.get("b")
        if isinstance(a,list) and isinstance(b,list) and len(a)!=len(b):
            errors.append("vector_dimensions_must_match")
    if operation in {"statistics.correlation","statistics.covariance","statistics.linear_regression",
                     "statistics.welch_t_test"}:
        x,y=data.get("x"),data.get("y")
        if operation=="statistics.welch_t_test":
            x,y=data.get("sample_a"),data.get("sample_b")
        if isinstance(x,list) and isinstance(y,list) and len(x)!=len(y) and operation!="statistics.welch_t_test":
            errors.append("sample_lengths_must_match")
    if operation in {"graph.topological_sort","graph.strongly_connected_components","graph.maximum_flow",
                     "graph.dijkstra","graph.minimum_spanning_tree","discrete.shortest_path"}:
        nodes=data.get("nodes")
        edges=data.get("edges")
        if isinstance(nodes,list) and isinstance(edges,list):
            node_set=set(nodes)
            for index,edge in enumerate(edges):
                if len(edge)>=2 and (edge[0] not in node_set or edge[1] not in node_set):
                    errors.append("graph_edge_references_unknown_node")
                    break
        if operation in {"graph.dijkstra","discrete.shortest_path"}:
            if data.get("start") not in set(nodes or []) or data.get("goal") not in set(nodes or []):
                errors.append("graph_terminals_must_exist")
        if operation=="graph.maximum_flow":
            if data.get("source") not in set(nodes or []) or data.get("sink") not in set(nodes or []) or data.get("source")==data.get("sink"):
                errors.append("flow_terminals_must_be_distinct_existing_nodes")
    if operation.startswith("geometry.") and operation in {"geometry.area","geometry.perimeter","geometry.volume","geometry.surface_area"}:
        shape=data.get("shape")
        dims=data.get("dimensions")
        if isinstance(shape,str) and isinstance(dims,dict):
            allowed=None
            if operation in {"geometry.area","geometry.perimeter"}:
                allowed={
                    "square":{"side"},"rectangle":{"length","width"},"circle":{"radius"},
                    "triangle":{"base","height"} if operation=="geometry.area" else {"a","b","c"},
                    "trapezoid":{"base1","base2","height"},"parallelogram":{"base","height"},
                    "rhombus":{"diagonal1","diagonal2"},
                }
                if operation=="geometry.perimeter":
                    allowed={"square":{"side"},"rectangle":{"length","width"},"circle":{"radius"},"triangle":{"a","b","c"}}
            elif operation=="geometry.volume":
                allowed={"cube":{"side"},"cuboid":{"length","width","height"},
                         "cylinder":{"radius","height"},"sphere":{"radius"},"cone":{"radius","height"}}
            else:
                allowed={"cube":{"side"},"cuboid":{"length","width","height"},
                         "sphere":{"radius"},"cylinder":{"radius","height"}}
            expected=allowed.get(shape)
            if expected is None or set(dims)!=expected:
                errors.append("geometry_shape_dimension_contract_mismatch")
    if operation=="geometry.point_in_polygon" and "point" not in data:
        errors.append("point_in_polygon_point_required")
    if operation=="geometry.triangle_classify":
        sides=data.get("sides")
        if isinstance(sides,list) and len(sides)==3:
            values=[_exact(v) for v in sides]
            if all(v is not None and v>0 for v in values):
                a,b,c=values
                if a+b<=c or a+c<=b or b+c<=a:
                    errors.append("triangle_inequality_violated")
    if operation=="number_theory.proportion_wilson_interval":
        successes,n=_integer(data.get("successes")),_integer(data.get("sample_size"))
        if successes is not None and n is not None and successes>n:
            errors.append("successes_exceed_sample_size")
    if operation=="number_theory.modular_inverse":
        value,modulus=_integer(data.get("value")),_integer(data.get("modulus"))
        if value is not None and modulus is not None and gcd(value,modulus)!=1:
            errors.append("modular_inverse_requires_coprime_value")
    return SemanticValidation("FAIL" if errors else "PASS",tuple(sorted(set(errors))),tuple(sorted(rule)))


def semantic_contract_coverage() -> dict[str,Any]:
    registry=load_operation_contract_registry()["operations"]
    implemented=set(registry)&set(_RULES)
    return {
        "schema":"fahmyar.semantic_operation_contract_coverage",
        "version":"1.0.0",
        "operation_count":len(registry),
        "semantic_contract_implemented_count":len(implemented),
        "semantic_contract_not_implemented_count":len(registry)-len(implemented),
        "operations":{
            name:{"status":"IMPLEMENTED" if name in implemented else "NOT_IMPLEMENTED",
                  "fields":_RULES.get(name,{})}
            for name in sorted(registry)
        },
        "non_claims":[
            "NOT_IMPLEMENTED operations are not semantically validated",
            "implemented contracts are not mathematical correctness proofs",
            "solver execution and independent verification remain separate",
        ],
    }
