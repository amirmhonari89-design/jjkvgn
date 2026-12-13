"""One accepted sample per public operation; all payloads are synthetic fixtures."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from fahmyar_core.math_workbench import OPERATIONS, solve_math_request


SAMPLES = {
    "arithmetic.evaluate": {"expression": "1/2+3/4"},
    "arithmetic.sqrt": {"value": "2"},
    "fraction.simplify": {"numerator": 12, "denominator": 18},
    "percentage.of": {"percent": 15, "value": 200},
    "percentage.change": {"old": 80, "new": 100},
    "ratio.simplify": {"values": [12, 18]},
    "ratio.split": {"values": [2, 3], "total": 50},
    "number_theory.gcd": {"values": [12, 18]},
    "number_theory.lcm": {"values": [4, 6]},
    "number_theory.is_prime": {"value": 97},
    "number_theory.factorize": {"value": 84},
    "combinatorics.factorial": {"n": 5},
    "combinatorics.permutation": {"n": 5, "r": 2},
    "combinatorics.combination": {"n": 5, "r": 2},
    "statistics.describe": {"values": [1, 2, 2, 4]},
    "probability.classical": {"favorable": 2, "total": 5},
    "probability.complement": {"p": "2/5"},
    "probability.union": {"p_a": "1/2", "p_b": "1/3", "p_intersection": "1/6"},
    "probability.independent_product": {"p_a": "1/2", "p_b": "1/3", "independent": True},
    "probability.conditional": {"p_intersection": "1/6", "p_b": "1/2"},
    "geometry.area": {"shape": "circle", "dimensions": {"radius": 2}},
    "geometry.perimeter": {"shape": "rectangle", "dimensions": {"length": 5, "width": 3}},
    "geometry.volume": {"shape": "cube", "dimensions": {"side": 3}},
    "geometry.surface_area": {"shape": "sphere", "dimensions": {"radius": 2}},
    "algebra.polynomial.simplify": {"expression": "x^2+2x+x^2"},
    "algebra.polynomial.evaluate": {"expression": "x^2+1", "at": 3},
    "algebra.polynomial.solve": {"equation": "x^2-5x+6=0"},
    "algebra.inequality.solve": {"inequality": "x^2-4>0"},
    "algebra.polynomial.derivative": {"expression": "3x^2+2x"},
    "calculus.polynomial.integral": {"expression": "2x+1"},
    "calculus.polynomial.definite_integral": {"expression": "2x", "lower": 0, "upper": 2},
    "sequences.arithmetic": {"first": 2, "difference": 3, "n": 5},
    "sequences.geometric": {"first": 2, "ratio": 3, "n": 4},
    "coordinate_geometry.midpoint": {"point1": [0, 0], "point2": [4, 6]},
    "coordinate_geometry.distance": {"point1": [0, 0], "point2": [3, 4]},
    "coordinate_geometry.slope": {"point1": [0, 1], "point2": [2, 5]},
    "vectors.add": {"a": [1, 2], "b": [3, 4]},
    "vectors.subtract": {"a": [3, 4], "b": [1, 2]},
    "vectors.dot": {"a": [1, 2, 3], "b": [4, 5, 6]},
    "vectors.cross": {"a": [1, 0, 0], "b": [0, 1, 0]},
    "vectors.magnitude": {"a": [3, 4]},
    "linear_algebra.determinant": {"matrix": [[2, 1], [1, -1]]},
    "linear_algebra.inverse": {"matrix": [[1, 2], [3, 4]]},
    "linear_algebra.solve_system": {"matrix": [[2, 1], [1, -1]], "vector": [5, 1]},
    "complex.add": {"a": {"real": 1, "imaginary": 2}, "b": {"real": 3, "imaginary": -1}},
    "complex.subtract": {"a": {"real": 1, "imaginary": 2}, "b": {"real": 3, "imaginary": -1}},
    "complex.multiply": {"a": {"real": 1, "imaginary": 2}, "b": {"real": 3, "imaginary": -1}},
    "complex.divide": {"a": {"real": 1, "imaginary": 2}, "b": {"real": 3, "imaginary": -1}},
    "complex.conjugate": {"value": {"real": 1, "imaginary": 2}},
    "complex.modulus": {"value": {"real": 1, "imaginary": 2}},
    "complex.power_integer": {"value": {"real": 1, "imaginary": 2}, "exponent": 3},
    "trigonometry.special_angle": {"function": "sin", "angle_degrees": 30},
}


@pytest.mark.parametrize("operation", sorted(SAMPLES))
def test_every_registered_operation_has_a_working_smoke_fixture(operation):
    assert operation in OPERATIONS
    output = solve_math_request({"operation": operation, "data": SAMPLES[operation]})
    assert output["status"] == "solved", {"operation": operation, "output": output}
    schema_path = Path(__file__).resolve().parents[1] / "schemas" / "math_workbench_output_v1.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(output)


def test_smoke_fixture_inventory_is_exactly_the_public_registry():
    assert set(SAMPLES) == set(OPERATIONS)
