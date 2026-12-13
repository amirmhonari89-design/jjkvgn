"""Write semantic input-contract coverage for the full operation registry."""
from __future__ import annotations
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from fahmyar_core.semantic_contracts import semantic_contract_coverage
if __name__=="__main__":
    report=semantic_contract_coverage()
    path=ROOT/"reports"/"SEMANTIC_OPERATION_CONTRACT_COVERAGE_v1.0.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(f"SEMANTIC_CONTRACT_COVERAGE:{report['semantic_contract_implemented_count']}/{report['operation_count']};NOT_IMPLEMENTED={report['semantic_contract_not_implemented_count']}")
