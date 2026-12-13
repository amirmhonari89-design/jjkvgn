from tools.audit_operation_evidence_matrix import build_report


def test_operation_evidence_matrix_covers_exact_registry_and_reports_partial_truthfully():
    report = build_report()
    assert report["summary"]["operation_count"] == 126
    assert report["summary"]["handler_missing_count"] == 0
    assert report["summary"]["contract_registry_missing_count"] == 0
    assert report["overall_status"] == "PARTIAL_NOT_RELEASE_READY"
    assert report["summary"]["operations_with_complete_test_matrix"] == 0
    assert all(row["review_status"] == "PARTIAL" for row in report["operations"].values())
    assert all(row["verifier_evidence_level"] != "INDEPENDENT_PROOF" for row in report["operations"].values())
