from tools.audit_operation_evidence_matrix import build_report


def test_operation_evidence_matrix_covers_exact_registry_and_reports_partial_truthfully():
    report = build_report()
    assert report["summary"]["operation_count"] == 126
    assert report["summary"]["handler_missing_count"] == 0
    assert report["summary"]["operations_with_runtime_callable_source"] == 126
    assert report["summary"]["contract_registry_missing_count"] == 0
    assert all(row["handler_callable"] for row in report["operations"].values())
    assert all(row["handler_source_file"] and row["handler_source_line"] for row in report["operations"].values())
    assert report["overall_status"] == "PARTIAL_NOT_RELEASE_READY"
    assert report["summary"]["operations_with_complete_test_matrix"] == 0
    assert all(row["review_status"] == "PARTIAL" for row in report["operations"].values())
    assert all(row["verifier_evidence_level"] != "INDEPENDENT_PROOF" for row in report["operations"].values())


def test_operation_evidence_matrix_counts_optional_fields_checked_in_manual_branches():
    report = build_report()
    derivative = report["operations"]["calculus.derivative"]
    assert "order" in derivative["optional_fields_with_manual_branch_checks"]
    bisection = report["operations"]["numerical.bisection"]
    assert "tolerance" in bisection["optional_fields_with_manual_branch_checks"]
    assert "max_iterations" in bisection["optional_fields_with_manual_branch_checks"]
    assert report["summary"]["optional_fields_with_detectable_validation_total"] >= 28


def test_evidence_matrix_marks_126_runtime_solver_and_empty_payload_smokes_when_wired():
    report = build_report()
    assert report["summary"]["operations_with_runtime_solver_smoke_test"] == 126
    assert report["summary"]["operations_with_empty_payload_rejection_test"] == 126
    for row in report["operations"].values():
        assert row["runtime_solver_smoke_test"] == "DEFINED_IN_CI_FOR_ALL_126"
        assert row["empty_payload_rejection_test"] == "DEFINED_IN_CI_FOR_ALL_126"
        assert row["test_matrix_scope"].startswith("valid_runtime_sample")
