import json
from pathlib import Path

from fahmyar_core.advanced_math import ADVANCED_OPERATIONS
from fahmyar_core.math_workbench import OPERATIONS
from tools.audit_verifier_coverage import coverage_sets


def test_every_registered_operation_has_an_explicit_verifier_route():
    root = Path(__file__).resolve().parents[1]
    registry = json.loads((root / "reports" / "MATH_OPERATIONS_REGISTRY_v4.0.json").read_text(encoding="utf-8"))
    registered = {item["operation"] for item in registry["records"]}
    batch_1_to_10, legacy_fallback, batch11, covered = coverage_sets()
    solver = set(OPERATIONS) | set(ADVANCED_OPERATIONS)

    assert len(registered) == 126
    assert solver == registered
    assert len(batch_1_to_10 & registered) == 100
    assert len(legacy_fallback & registered) == 8
    assert len(batch11 & registered) == 18
    assert covered & registered == registered
    assert covered - registered == set()
