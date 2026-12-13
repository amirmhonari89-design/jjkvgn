#!/usr/bin/env python3
"""Reconstruct the TASK-010 R1 Dataset and Vectors from the eight exact source parts.

This is a transparent developer utility. It preserves all supplied record labels and
source-provenance metadata; it does not compute or alter record_sha256 values.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def extract_block(source_dir: Path, filename: str, begin: str, end: str) -> str:
    text = (source_dir / filename).read_text(encoding="utf-8")
    start = text.index(begin) + len(begin)
    finish = text.index(end, start)
    lines = text[start:finish].splitlines()
    return "\n".join(
        line for line in lines
        if not (line.strip() and set(line.strip()) == {"="})
    ).strip()


def extract_three_user_records(source_dir: Path) -> list[dict[str, Any]]:
    text = (source_dir / "PART_2A_R1.txt").read_text(encoding="utf-8")
    anchor = text.index('"sample_id": "USR-001"')
    start = text.rfind("{", 0, anchor)
    decoder = json.JSONDecoder()
    records = []
    cursor = start
    for _ in range(3):
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        record, cursor = decoder.raw_decode(text, cursor)
        records.append(record)
        while cursor < len(text) and (text[cursor].isspace() or text[cursor] == ","):
            cursor += 1
    if {item["sample_id"] for item in records} != {"USR-001", "USR-002", "USR-003"}:
        raise ValueError("PART_2A_R1 did not contain exactly USR-001..003")
    return records


def build_dataset(source_dir: Path) -> dict[str, Any]:
    raw = extract_block(
        source_dir,
        "PART_2A.txt",
        "BEGIN SOURCE: DATASET_V0_3_3_JSON_AS_TEXT (COMPLETE — 27/27 records, all deltas applied once)",
        "END SOURCE: DATASET_V0_3_3_JSON_AS_TEXT",
    )
    dataset = json.loads(raw)
    replacements = {item["sample_id"]: item for item in extract_three_user_records(source_dir)}
    replaced = set()
    for index, record in enumerate(dataset["examples"]):
        sample_id = record.get("sample_id")
        if sample_id in replacements:
            dataset["examples"][index] = replacements[sample_id]
            replaced.add(sample_id)
    if replaced != set(replacements):
        raise ValueError("Could not replace exactly USR-001..003 from PART_2A_R1")

    dataset["schema"]["annotation_review_history"] = (
        "fahmyar:fixture_metadata:annotation_review_history:v1.2"
    )
    migration = dataset.get("migration_from_v0_2", "")
    note = (
        " R1 (2026-11-28): QP2A audit corrections; USR-001..003 gain "
        "annotation_review_history (metadata only; source content and shipped labels untouched); "
        "USR-003 compressed proposal remains PENDING."
    )
    if note.strip() not in migration:
        dataset["migration_from_v0_2"] = migration + note
    return dataset


def build_vectors(source_dir: Path) -> dict[str, Any]:
    blocks = [
        (
            "PART_2B-1.txt",
            "TEST_VECTORS_V0_1_6_R1_HEADER_AND_CASES_1_33_JSON_AS_TEXT",
            "END SOURCE: TEST_VECTORS_V0_1_6_R1_HEADER_AND_CASES_1_33_JSON_AS_TEXT",
        ),
        (
            "PART_2B-2.txt",
            "TEST_VECTORS_V0_1_6_R1_CASES_34_71_JSON_AS_TEXT (ROLE-001..ROLE-038, COMPLETE)",
            "END SOURCE: TEST_VECTORS_V0_1_6_R1_CASES_34_71_JSON_AS_TEXT",
        ),
        (
            "PART_2C-1.txt",
            "TEST_VECTORS_V0_1_6_R1_CASES_72_98_JSON_AS_TEXT (TASK008-M01..M27, COMPLETE)",
            "END SOURCE: TEST_VECTORS_V0_1_6_R1_CASES_72_98_JSON_AS_TEXT",
        ),
        (
            "PART_2C-2.txt",
            "TEST_VECTORS_V0_1_6_R1_CASES_99_125_JSON_AS_TEXT (TASK009-M01..M27, COMPLETE)",
            "END SOURCE: TEST_VECTORS_V0_1_6_R1_CASES_99_125_JSON_AS_TEXT",
        ),
        (
            "PART_2C-3.txt",
            "TEST_VECTORS_V0_1_6_R1_CASES_126_154_JSON_AS_TEXT (TASK-010, COMPLETE 29) + TAILS",
            "END SOURCE: TEST_VECTORS_V0_1_6_R1_CASES_126_154_JSON_AS_TEXT",
        ),
    ]

    cases: list[dict[str, Any]] = []
    header_prefix: str | None = None
    for block_index, (filename, begin, end) in enumerate(blocks):
        content = extract_block(source_dir, filename, "BEGIN SOURCE: " + begin, end)
        for line in content.splitlines():
            candidate = line.strip()
            if candidate.startswith("{") and '"test_id"' in candidate:
                parsed = json.loads(candidate[:-1] if candidate.endswith(",") else candidate)
                if "test_id" in parsed:
                    cases.append(parsed)
        if block_index == 0:
            marker = '"cases":['
            header_prefix = content[: content.index(marker)] + marker

    if header_prefix is None:
        raise ValueError("Could not locate the vector artifact header")

    tail = (source_dir / "PART_2C-3.txt").read_text(encoding="utf-8")
    section_start = tail.index("BEGIN SOURCE: TEST_VECTORS_V0_1_6_R1_CASES_126_154_JSON_AS_TEXT")
    footer_start = tail.index('"audit_note":', section_start)
    footer_end = tail.index("\n}", footer_start)
    footer = tail[footer_start:footer_end].strip()

    payload = (
        header_prefix
        + "\n"
        + ",\n".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in cases)
        + "],\n"
        + footer
        + "\n}"
    )
    return json.loads(payload)


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=root / "source_parts")
    parser.add_argument("--output-dir", type=Path, default=root / "tests" / "fixtures" / "task010")
    args = parser.parse_args()

    dataset = build_dataset(args.source_dir)
    vectors = build_vectors(args.source_dir)
    dataset_path = args.output_dir / "Dataset_v0.3.3-R1.json"
    vectors_path = args.output_dir / "Vectors_v0.1.6-R1.json"
    write_json(dataset_path, dataset)
    write_json(vectors_path, vectors)

    dataset_ids = [item["sample_id"] for item in dataset["examples"]]
    vector_ids = [item["test_id"] for item in vectors["cases"]]
    if len(dataset_ids) != 27 or len(set(dataset_ids)) != 27:
        raise ValueError("Dataset inventory must contain 27 unique records")
    if len(vector_ids) != 154 or len(set(vector_ids)) != 154:
        raise ValueError("Vectors inventory must contain 154 unique records")
    print(f"Dataset: {len(dataset_ids)} records; Vectors: {len(vector_ids)} records")
    print(f"Total: {len(dataset_ids) + len(vector_ids)} records")
    print(f"Output: {dataset_path}")
    print(f"Output: {vectors_path}")
    print("Record source_provenance hashes are preserved as NOT_RUN; this script does not rewrite them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
