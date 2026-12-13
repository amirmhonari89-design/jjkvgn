"""Reviewed semantic input contracts beyond required/optional key checks.

Only explicit rules are marked implemented. Unreviewed operations are reported
as NOT_IMPLEMENTED; no types, ranges or invariants are inferred from names.
"""
from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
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
    if not isinstance(value, str) or len(value) > 100:
        return None
    text = value.strip()
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:/[+-]?\d+)?", text):
        return None
    try:
        if "/" in text:
            n, d = text.split("/", 1)
            if int(d) == 0: return None
            return Fraction(int(n), int(d))
        return Fraction(Decimal(text))
    except (ValueError, ArithmeticError):
        return None

def _integer(value: Any) -> int | None:
    number = _exact(value)
    return number.numerator if number is not None and number.denominator == 1 else None

# These rules were checked against the corresponding operation guards/kernels.
_RULES = {
 "arithmetic.sqrt": {"value":"nonnegative_number"},
 "percentage.of": {"percent":"number","value":"number"},
 "percentage.change": {"old":"nonzero_number","new":"number"},
 "fraction.simplify": {"numerator":"integer","denominator":"nonzero_integer"},
 "combinatorics.factorial": {"n":"integer_0_1000"},
 "combinatorics.permutation": {"n":"integer_0_1000","r":"integer_0_1000"},
 "combinatorics.combination": {"n":"integer_0_1000","r":"integer_0_1000"},
 "probability.classical": {"favorable":"integer_nonnegative","total":"integer_positive"},
 "probability.complement": {"p":"probability"},
 "probability.union": {"p_a":"probability","p_b":"probability","p_intersection":"probability"},
 "probability.independent_product": {"p_a":"probability","p_b":"probability","independent":"true"},
 "probability.conditional": {"p_intersection":"probability","p_b":"probability_positive"},
 "ratio.simplify": {"values":"nonnegative_list_2_20"},
 "ratio.split": {"values":"nonnegative_list_2_20","total":"nonnegative_number"},
 "statistics.describe": {"values":"number_list_1_1000"},
}

def _field_error(value: Any, rule: str, field: str) -> str | None:
    if rule == "true":
        return None if value is True else field+":must_be_true_boolean"
    if rule in {"integer","nonzero_integer","integer_0_1000","integer_nonnegative","integer_positive"}:
        n = _integer(value)
        if n is None: return field+":must_be_exact_integer"
        if rule == "nonzero_integer" and n == 0: return field+":must_be_nonzero"
        if rule == "integer_0_1000" and not 0 <= n <= 1000: return field+":out_of_range_0_1000"
        if rule == "integer_nonnegative" and n < 0: return field+":must_be_nonnegative"
        if rule == "integer_positive" and n < 1: return field+":must_be_positive"
        return None
    if rule.endswith("list_2_20") or rule.endswith("list_1_1000"):
        lo, hi = (2,20) if "2_20" in rule else (1,1000)
        if not isinstance(value,list) or not lo <= len(value) <= hi:
            return field+f":must_be_list_{lo}_{hi}"
        for i,item in enumerate(value):
            n=_exact(item)
            if n is None: return field+f"[{i}]:must_be_exact_number"
            if rule.startswith("nonnegative") and n < 0:
                return field+f"[{i}]:must_be_nonnegative"
        return None
    n=_exact(value)
    if n is None: return field+":must_be_exact_number"
    if rule == "nonnegative_number" and n < 0: return field+":must_be_nonnegative"
    if rule == "nonzero_number" and n == 0: return field+":must_be_nonzero"
    if rule == "probability" and not 0 <= n <= 1: return field+":probability_out_of_range"
    if rule == "probability_positive" and not 0 < n <= 1: return field+":must_be_in_0_1"
    return None

def validate_operation_semantics(operation: str, data: dict[str, Any]) -> SemanticValidation:
    registry=load_operation_contract_registry()["operations"]
    if operation not in registry or not isinstance(data,dict):
        return SemanticValidation("UNAVAILABLE",("operation_or_data_unavailable",))
    contract=get_operation_contract(operation)
    if contract is None: return SemanticValidation("UNAVAILABLE",("field_contract_unavailable",))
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
            if issue: errors.append(issue)
    if operation=="probability.classical":
        f,t=_integer(data.get("favorable")),_integer(data.get("total"))
        if f is not None and t is not None and f>t: errors.append("favorable_exceeds_total")
    if operation in {"combinatorics.permutation","combinatorics.combination"}:
        n,r=_integer(data.get("n")),_integer(data.get("r"))
        if n is not None and r is not None and r>n: errors.append("r_exceeds_n")
    if operation=="probability.union":
        a,b,i=(_exact(data.get(k)) for k in ("p_a","p_b","p_intersection"))
        if None not in (a,b,i) and (i>min(a,b) or a+b-i>1): errors.append("inconsistent_probability_events")
    if operation=="probability.conditional":
        i,b=_exact(data.get("p_intersection")),_exact(data.get("p_b"))
        if i is not None and b is not None and i>b: errors.append("intersection_exceeds_condition")
    if operation in {"ratio.simplify","ratio.split"}:
        values=data.get("values")
        if isinstance(values,list):
            numbers=[_exact(v) for v in values]
            if numbers and all(v is not None for v in numbers) and sum(numbers,Fraction(0))==0:
                errors.append("ratio_parts_all_zero")
    return SemanticValidation("FAIL" if errors else "PASS",tuple(sorted(set(errors))),tuple(sorted(rule)))

def semantic_contract_coverage() -> dict[str,Any]:
    registry=load_operation_contract_registry()["operations"]
    implemented=set(registry)&set(_RULES)
    return {
      "schema":"fahmyar.semantic_operation_contract_coverage","version":"1.0.0",
      "operation_count":len(registry),
      "semantic_contract_implemented_count":len(implemented),
      "semantic_contract_not_implemented_count":len(registry)-len(implemented),
      "operations":{name:{"status":"IMPLEMENTED" if name in implemented else "NOT_IMPLEMENTED",
        "fields":_RULES.get(name,{})} for name in sorted(registry)},
      "non_claims":["NOT_IMPLEMENTED operations are not semantically validated",
        "implemented contracts are not mathematical correctness proofs",
        "solver execution and independent verification remain separate"],
    }
