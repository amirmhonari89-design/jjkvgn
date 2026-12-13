from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_local_import_script_is_loaded_before_application():
    html = (ROOT / "fahmyar_core/assets/web/index.html").read_text(encoding="utf-8")
    assert '<script src="/static/input_import.js" defer></script>' in html
    assert html.index('/static/input_import.js') < html.index('/static/app.js')


def test_import_ui_has_preview_and_explicit_apply_controls():
    html = (ROOT / "fahmyar_core/assets/web/index.html").read_text(encoding="utf-8")
    for element_id in (
        "mathImportFile", "mathImportFormat", "previewMathImport",
        "clearMathImport", "mathImportPreview", "applyMathImport",
    ):
        assert f'id="{element_id}"' in html
    assert 'type="file" accept=".json,.csv,application/json,text/csv"' in html


def test_import_ui_discloses_local_preview_and_csv_limits():
    html = (ROOT / "fahmyar_core/assets/web/index.html").read_text(encoding="utf-8")
    assert "۲۴ کیبی‌بایت" in html
    assert "۵۰۰ مقدار" in html
    assert "پیش‌نمایش محلی" in html


def test_file_parser_is_bounded_and_does_not_execute_input():
    source = (ROOT / "web/input_import.js").read_text(encoding="utf-8")
    assert "DEFAULT_MAX_BYTES = 24 * 1024" in source
    assert "DEFAULT_MAX_CSV_VALUES = 500" in source
    assert "JSON.parse" in source
    assert "eval(" not in source
    assert "new Function" not in source
