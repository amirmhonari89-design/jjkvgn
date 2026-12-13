"""Audit completeness and dimensional consistency of the exact unit catalog."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fahmyar_core.typed_ir_v2 import (
    _AFFINE_TO_BASE, _DIMENSION_AXES, _SAME_UNIT_ONLY, _UNIT_DIMENSIONS, _UNIT_TO_BASE,
    unit_dimension,
)


def build_report() -> dict[str, Any]:
    dimension_units = set(_UNIT_DIMENSIONS)
    transform_units = set(_UNIT_TO_BASE) | set(_AFFINE_TO_BASE) | set(_SAME_UNIT_ONLY)
    missing_transform = sorted(dimension_units - transform_units)
    orphan_transform = sorted(transform_units - dimension_units)
    bad_dimensions = sorted(
        unit for unit, vector in _UNIT_DIMENSIONS.items()
        if any(axis not in _DIMENSION_AXES or type(power) is not int or power == 0 for axis, power in vector.items())
    )
    bad_scales = sorted(unit for unit, scale in _UNIT_TO_BASE.items() if scale <= 0)
    bad_affine = sorted(
        unit for unit, (scale, _offset) in _AFFINE_TO_BASE.items() if scale <= 0
    )
    dimension_vectors = {
        unit: {axis: power for axis, power in sorted(vector.items())}
        for unit, vector in sorted(_UNIT_DIMENSIONS.items())
    }
    groups = {
        "dimensioned_unit_count": len(dimension_units),
        "exact_scale_count": len(_UNIT_TO_BASE),
        "affine_transform_count": len(_AFFINE_TO_BASE),
        "same_unit_only_count": len(_SAME_UNIT_ONLY),
        "missing_transform_count": len(missing_transform),
        "orphan_transform_count": len(orphan_transform),
    }
    passed = not any((missing_transform, orphan_transform, bad_dimensions, bad_scales, bad_affine))
    return {
        "schema": "fahmyar.unit_catalog_audit",
        "version": "1.0.0",
        "status": "PASS" if passed else "FAIL",
        "summary": groups,
        "missing_transform_units": missing_transform,
        "orphan_transform_units": orphan_transform,
        "invalid_dimension_units": bad_dimensions,
        "nonpositive_exact_scales": bad_scales,
        "nonpositive_affine_scales": bad_affine,
        "unit_dimensions": dimension_vectors,
        "policy": {
            "numeric_representation": "Fraction/Decimal only; binary float refused",
            "temperature": "exact rational affine transform to kelvin",
            "angles": "same-unit identity only; cross-conversion requires pi approximation and is unsupported",
            "count_units": "item and person are dimensionally count-like but are not semantically interchangeable",
            "unknown_units": "fail closed; no inferred conversion",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = build_report()
    path = ROOT / "reports" / "UNIT_CATALOG_AUDIT_v1.0.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        "UNIT_CATALOG:"
        f"units={report['summary']['dimensioned_unit_count']};"
        f"missing_transform={report['summary']['missing_transform_count']};"
        f"status={report['status']}"
    )
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
