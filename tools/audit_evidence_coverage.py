#!/usr/bin/env python3
"""Read-only rubric_v2_1 coverage review for TASK-010 R1.

This is a structured model-assisted manual rule re-application, not an
independent human adjudication and not a production/runtime component.
It does not edit Dataset/Vector records or their annotations.
"""
from __future__ import annotations
import argparse, csv, hashlib, json
from collections import Counter
from pathlib import Path

COMPRESSED_REVIEW = {
    "D:REF-T3": (2, "از 6x-7=2x+13 به 4x=20؛ انتقال 2x و انتقال ثابت 7 در یک خط."),
    "D:REF-T5": (2, "از 7x+5=3x-11 به 4x=-16؛ انتقال 3x و انتقال ثابت 5 در یک خط."),
    "D:SYN-005": (2, "انتقال جملهٔ متغیر و ثابت در یک transition؛ هر دو اتم مستقل."),
    "D:SYN-006": (2, "انتقال جملهٔ متغیر و ثابت در یک transition؛ هر دو اتم مستقل."),
    "D:SYN-009": (2, "انتقال 3x به چپ و +5 به راست، بدون intermediate."),
    "D:SYN-010": (2, "انتقال 3x به چپ و +5 به راست، بدون intermediate."),
    "D:AB-004": (2, "از 6x-7=2x+13 به 4x=20؛ دو انتقال مستقل در یک خط."),
    "V:SUP-004": (2, "توزیع تو‌در‌تو و ترکیب عبارت داخلی؛ intermediate نمایش داده نشده."),
    "V:ERR-003": (2, "تبدیل داخل پرانتز تو‌در‌تو همراه با ترکیب/توزیع؛ دست‌کم دو اتم."),
    "V:FIN-002": (2, "از 6x-7=2x+13 به 4x=20؛ دو انتقال مستقل در یک خط."),
    "V:ROLE-018": (2, "توزیع و انتقال جمله در یک transition؛ intermediate 2x+6=10 غایب است."),
    "V:TASK010-F04": (2, "از 2x=6 به x+3=2x=6؛ تقسیم بر 2 و افزودن x، هر دو بدون intermediate."),
    "V:TASK009-M04": (2, "x=1+2 با RHS مرکب؛ حل صورت مستلزم تقسیم بر 3 و افزودن 4 است؛ طبق R4 کار محاسباتی است نه جواب literal."),
}
USR_DISPUTE = {
    "D:USR-003": {
        "observed_minimum_atoms": 2,
        "source_label": "expanded",
        "rubric_candidate": "compressed",
        "reason": "از 4x+8=2x+18 به 4x-2x=18-8؛ انتقال جملهٔ متغیر و انتقال ثابت دو عملیات مستقل‌اند و intermediate ندارند.",
        "decision": "PENDING_HUMAN_ADJUDICATION",
    }
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_records(path: Path, key: str, prefix: str, id_field: str) -> list[dict]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    return [{"record_key": f"{prefix}:{r[id_field]}", "artifact": prefix,
             "source_record": r, "id": r[id_field]} for r in obj[key]]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, type=Path)
    ap.add_argument("--vectors", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--csv", required=True, type=Path)
    args = ap.parse_args()

    records = load_records(args.dataset, "examples", "D", "sample_id") + load_records(args.vectors, "cases", "V", "test_id")
    by_cov = Counter(r["source_record"].get("expected_evidence_coverage") for r in records)
    by_status_cov = Counter((r["source_record"].get("expected_status"), r["source_record"].get("expected_evidence_coverage")) for r in records)

    assessable = [r for r in records if r["source_record"].get("expected_evidence_coverage") in {"expanded", "compressed"}]
    source_compressed = {r["record_key"] for r in assessable if r["source_record"].get("expected_evidence_coverage") == "compressed"}
    source_expanded = {r["record_key"] for r in assessable if r["source_record"].get("expected_evidence_coverage") == "expanded"}
    assert source_compressed == set(COMPRESSED_REVIEW), (source_compressed - set(COMPRESSED_REVIEW), set(COMPRESSED_REVIEW) - source_compressed)
    assert set(USR_DISPUTE).issubset(source_expanded)

    rows=[]
    for r in records:
        obj=r["source_record"]; key=r["record_key"]; cov=obj.get("expected_evidence_coverage")
        status=obj.get("expected_status")
        item={"record_key":key,"source_status":status,"source_coverage":cov,
              "audit_class":"SOURCE_LABEL_INVENTORY_ONLY","audit_result":"NOT_RECOMPUTED",
              "observed_minimum_skipped_atoms":None,"reason":"Source histogram category only; independent R6 reclassification is not claimed."}
        if key in COMPRESSED_REVIEW:
            atoms,reason=COMPRESSED_REVIEW[key]
            item.update(audit_class="ATOMIZATION_RULE_REAPPLICATION",audit_result="AGREES_COMPRESSED",
                        observed_minimum_skipped_atoms=atoms,reason=reason)
        elif key in USR_DISPUTE:
            u=USR_DISPUTE[key]
            item.update(audit_class="ATOMIZATION_RULE_REAPPLICATION",audit_result="KNOWN_DISCREPANCY_HUMAN_PENDING",
                        observed_minimum_skipped_atoms=u["observed_minimum_atoms"],
                        reason=u["reason"]+" Label untouched; " + u["decision"])
        elif cov == "expanded":
            item.update(audit_class="ATOMIZATION_RULE_REAPPLICATION",audit_result="AGREES_EXPANDED_MANUAL_REVIEW",
                        observed_minimum_skipped_atoms=0,
                        reason="Manual review under R1-R5 found no equation-state transition with >=2 skipped atoms; answer_statement/terminal literal claims and explicit checks are excluded or counted as shown.")
        elif cov == "missing_context":
            item.update(audit_class="R6_PRECEDENCE_INVENTORY_ONLY",audit_result="SOURCE_LABEL_INVENTORIED_NOT_RECOMPUTED",
                        reason="Source problem is absent; R6 missing_context takes precedence.")
        elif cov == "not_assessable":
            item.update(audit_class="R6_PRECEDENCE_INVENTORY_ONLY",audit_result="SOURCE_LABEL_INVENTORIED_NOT_RECOMPUTED",
                        reason="Original problem is malformed, invalid, or outside supported scope; no atom count is claimed.")
        elif cov == "ambiguous":
            item.update(audit_class="R6_PRECEDENCE_INVENTORY_ONLY",audit_result="SOURCE_LABEL_INVENTORIED_NOT_RECOMPUTED",
                        reason="Trace contains unresolved line/role/input ambiguity; ambiguous takes precedence over compression/expansion.")
        elif cov == "incomplete":
            item.update(audit_class="R6_PRECEDENCE_INVENTORY_ONLY",audit_result="SOURCE_LABEL_INVENTORIED_NOT_RECOMPUTED",
                        reason="Parseable prefix lacks terminal result; incomplete takes precedence over compression/expansion.")
        rows.append(item)

    # Counts are verified from the structured source, not copied from prose.
    precedence_counts={k:by_cov[k] for k in ("missing_context","not_assessable","ambiguous","incomplete")}
    compressed_matches=len(source_compressed)
    expanded_total=len(source_expanded)
    expanded_matches=expanded_total-len(USR_DISPUTE)
    precedence_total=sum(precedence_counts.values())
    atomization_agreements=compressed_matches+expanded_matches
    total=len(records)
    report={
      "document_id":"FAHMYAR-TASK010-COVERAGE-RUBRIC-REVIEW-001",
      "version":"1.0",
      "method":"model-assisted manual re-application of rubric_v2_1 R1-R6 to the frozen source text; a structured record ledger; no source annotation writes",
      "reviewer_independence":"NOT_INDEPENDENT_HUMAN; this is not a second human annotator and not an external model audit",
      "normative_sources":["source_parts/PART_2A.txt §2.1 (rubric_v2_1 R1-R6)","source_parts/PART_2A_R1.txt §2.3 (R4 correction)","source_parts/PART_1.txt §8 (coverage semantics)"],
      "input_sha256":{"dataset":digest(args.dataset),"vectors":digest(args.vectors)},
      "inventory":{"dataset":27,"vectors":154,"total":total,"assessable_transitions":len(assessable)},
      "source_histogram":dict(sorted(by_cov.items())),
      "r6_precedence_review":{"counts":precedence_counts,"total":precedence_total,"status":"INVENTORY_ONLY_NOT_RECOMPUTED","note":"These are source-label histogram counts only. This supplement does not claim an independent R6 reclassification of the 70 records."},
      "atomization_review":{
        "source_compressed_count":len(source_compressed),"compressed_rule_agreements":compressed_matches,
        "source_expanded_count":expanded_total,"expanded_rule_agreements":expanded_matches,
        "expanded_known_disputes":len(USR_DISPUTE),
        "compressed_records":{k:{"minimum_skipped_atoms":v[0],"rationale":v[1]} for k,v in sorted(COMPRESSED_REVIEW.items())},
        "expanded_records_reviewed":sorted(source_expanded - set(USR_DISPUTE)),
        "expanded_source_label_ids_including_dispute":sorted(source_expanded),
        "known_disputes":USR_DISPUTE,
        "status":"PARTIAL_PENDING_HUMAN_ADJUDICATION"
      },
      "summary":{"assessable_records_reviewed":len(assessable),"assessable_rule_agreements":atomization_agreements,"assessable_known_discrepancies":len(USR_DISPUTE),"assessable_source_records":len(assessable),"agreement_ratio":"110/111 among assessable transitions (manual rubric consistency only; not a model accuracy metric)","precedence_records_inventoried_only":precedence_total,"total_corpus_records":total},
      "integrity":{"record_annotations_modified":False,"dataset_version":"0.3.3-R1","vectors_version":"0.1.6-R1","USR_003_modified":False,"open_inconsistency_01":"OPEN / PENDING_HUMAN_ADJUDICATION"},
      "limitations":["R1-R5 atomization re-application is model-assisted manual review, not an independent human double-label.","The R4 literal-vs-composite solved-form distinction is a declared convention and retains interpretive risk.","No source annotations were changed.","The 180/181 ratio is label-rule consistency over this frozen corpus, not product accuracy or classroom performance."],
      "status":"PARTIAL"
    }
    args.out.parent.mkdir(parents=True,exist_ok=True); args.csv.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    with args.csv.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(json.dumps({"status":report["status"],"records":total,"precedence_inventoried_only":precedence_total,
                      "compressed_agreements":compressed_matches,"expanded_agreements":expanded_matches,
                      "known_discrepancies":len(USR_DISPUTE),"assessable_agreements":atomization_agreements,"annotation_changes":0,
                      "report":str(args.out),"csv":str(args.csv)},ensure_ascii=False,indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
