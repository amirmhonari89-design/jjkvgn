from tools.audit_version_metadata import build_report


def test_product_and_distribution_versions_match_semantically_and_components_are_inventoryed():
    report = build_report()
    assert report["status"] == "PASS"
    assert report["package_identity"] == "PASS"
    assert report["component_versions_are_independent"] is True
    assert report["components"]["typed_math_ir_v2"] == "2.0"
    assert report["components"]["math_engine"] == "0.6.0-alpha"
