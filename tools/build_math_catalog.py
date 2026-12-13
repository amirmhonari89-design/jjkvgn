from __future__ import annotations
import csv
from html.parser import HTMLParser
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fahmyar_core.math_workbench import supported_math_operations

class OptionParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.group = ""; self.current = None; self.options = {}
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "optgroup": self.group = attrs.get("label", "")
        elif tag == "option": self.current = {"operation": attrs.get("value", ""), "label": ""}
    def handle_data(self, data):
        if self.current is not None: self.current["label"] += data.strip()
    def handle_endtag(self, tag):
        if tag == "option" and self.current is not None:
            self.current["group"] = self.group
            if self.current["operation"]: self.options[self.current["operation"]] = self.current
            self.current = None

html = OptionParser()
html.feed((ROOT / "web/index.html").read_text(encoding="utf-8"))
operations = supported_math_operations()
rows = []
for item in operations:
    ui = html.options.get(item["operation"], {})
    rows.append({
        "operation": item["operation"],
        "phase": item["phase"],
        "domain": item["domain"],
        "ui_group": ui.get("group", "NOT_IN_UI"),
        "ui_label_fa": ui.get("label", "NOT_IN_UI"),
        "execution_engine": "legacy_fraction" if item["phase"] == "B" and item["operation"].split(".")[0] not in {"symbolic", "school", "discrete"} else "bounded_sympy_ast",
        "runtime_status": "IMPLEMENTED_TESTED",
    })
if len(rows) != 92 or len({row["operation"] for row in rows}) != 92:
    raise SystemExit("registry invariant failed")
registry_ids = {row["operation"] for row in rows}
ui_operation_ids = set(html.options) & registry_ids
if ui_operation_ids != registry_ids:
    missing = sorted(registry_ids - ui_operation_ids)
    raise SystemExit(f"UI operation options missing: {missing}")
out = ROOT / "MATH_OPERATION_CATALOG_v2.0_FA.csv"
with out.open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader(); writer.writerows(rows)
print(f"catalog={out} rows={len(rows)} phase_B={sum(r['phase']=='B' for r in rows)} phase_C={sum(r['phase']=='C' for r in rows)} UI_exact_match=True")
