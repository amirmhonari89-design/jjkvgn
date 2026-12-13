from unittest.mock import patch

import pytest

from fahmyar_core.ir_bridge_v2 import (
    build_operation_ir_v2,
    typed_ir_v2_fingerprint,
)
from fahmyar_core.math_worker import _run


def _request():
    operation = "algebra.polynomial.solve"
    data = {"equation": "x^2 - 5*x + 6 = 0"}
    digest = typed_ir_v2_fingerprint(build_operation_ir_v2(operation, data).ir)
    return {"operation": operation, "data": data, "typed_ir_v2_fingerprint": digest}


def test_worker_requires_exact_ir_v2_binding_before_solver_dispatch():
    request = _request()
    request["typed_ir_v2_fingerprint"] = "0" * 64
    with patch("fahmyar_core.math_workbench.solve_math_request") as solver:
        with pytest.raises(ValueError, match="typed_ir_v2_execution_binding_mismatch"):
            _run(request)
        solver.assert_not_called()


def test_worker_rebuilds_ir_v2_before_legacy_handler_dispatch():
    result = _run(_request())
    assert result["solver_output"]["status"] == "solved"
    assert result["verification"]["status"] == "pass"
    assert result["typed_ir_v2_execution"] == {
        "status": "PASS",
        "schema_version": "2.0",
        "binding": "operation_data_to_ir_v2_digest",
        "solver_adapter": "legacy_structured_arguments",
    }


def test_worker_legacy_payload_is_still_supported_without_v2_claim():
    result = _run({
        "operation": "algebra.polynomial.solve",
        "data": {"equation": "x^2 - 5*x + 6 = 0"},
    })
    assert result["solver_output"]["status"] == "solved"
    assert "typed_ir_v2_execution" not in result
