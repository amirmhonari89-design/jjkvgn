from tools.audit_unit_catalog import build_report


def test_every_registered_unit_has_an_explicit_conversion_policy():
    report = build_report()
    assert report["status"] == "PASS"
    assert report["summary"]["missing_transform_count"] == 0
    assert report["summary"]["orphan_transform_count"] == 0
    assert report["summary"]["dimensioned_unit_count"] >= 65
    assert report["policy"]["angles"].startswith("same-unit identity only")
