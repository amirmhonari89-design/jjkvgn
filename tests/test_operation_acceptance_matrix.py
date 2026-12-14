from tools.audit_operation_acceptance_matrix import build_acceptance_matrix


def test_acceptance_matrix_covers_exactly_126_core_and_advanced_operations():
    report = build_acceptance_matrix()
    consistency = report["consistency"]
    assert consistency["status"] == "PASS"
    assert consistency["registry_operation_count"] == 126
    assert consistency["core_operation_count"] == 52
    assert consistency["advanced_operation_count"] == 74
    assert consistency["solver_operation_count"] == 126
    assert set(report["operations"]) == {
        name for name in report["operations"]
    }


def test_acceptance_matrix_never_converts_route_presence_to_independence_proof():
    report = build_acceptance_matrix()
    rows = report["operations"]
    for row in rows.values():
        if row["verifier_route_status"] == "PASS":
            assert row["verifier_independence_status"] in {"PASS", "UNKNOWN"}
            if row["verifier_independence_status"] == "UNKNOWN":
                assert "does not establish" in row["verifier_independence_evidence"]
        else:
            assert row["verifier_independence_status"] == "FAIL"


def test_acceptance_matrix_reports_optional_gaps_explicitly():
    report = build_acceptance_matrix()
    for row in report["operations"].values():
        assert "unvalidated_optional_fields" in row
        assert "semantic_status" in row
        if row["unvalidated_optional_fields"]:
            assert row["semantic_status"] != "PASS"


def test_acceptance_matrix_marks_unknown_without_complete_evidence():
    report = build_acceptance_matrix()
    statuses = report["summary"]["acceptance_status_counts"]
    assert statuses["UNKNOWN"] > 0
    assert sum(statuses.values()) == 126
    assert len(report["non_claims"]) >= 4
