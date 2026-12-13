import hashlib
import json
from pathlib import Path

from tools.reconstruct_task010 import build_dataset, build_vectors

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "source_parts"
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "task010"


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_exact_task010_source_parts_reconstruct_the_shipped_records():
    rebuilt_dataset = build_dataset(SOURCE_DIR)
    rebuilt_vectors = build_vectors(SOURCE_DIR)
    shipped_dataset = _read_json(FIXTURE_DIR / "Dataset_v0.3.3-R1.json")
    shipped_vectors = _read_json(FIXTURE_DIR / "Vectors_v0.1.6-R1.json")

    assert rebuilt_dataset == shipped_dataset
    assert rebuilt_vectors == shipped_vectors
    assert len(rebuilt_dataset["examples"]) == 27
    assert len(rebuilt_vectors["cases"]) == 154


def test_user_submitted_records_remain_unchanged_and_hashes_remain_not_run():
    dataset = _read_json(FIXTURE_DIR / "Dataset_v0.3.3-R1.json")
    user_records = [r for r in dataset["examples"] if r["sample_id"].startswith("USR-")]
    assert {r["sample_id"] for r in user_records} == {"USR-001", "USR-002", "USR-003"}
    for record in user_records:
        provenance = record["source_provenance"]
        assert provenance["record_sha256"] is None
        assert provenance["hash_status"] == "NOT_RUN_pending_canonical_recomputation"
    usr003 = next(r for r in user_records if r["sample_id"] == "USR-003")
    assert usr003["expected_evidence_coverage"] == "expanded"
    assert usr003["annotation_review_history"][-1]["adjudication_status"] == "pending_human_adjudication"


def test_original_uploaded_source_archive_sha256_is_pinned():
    archive = SOURCE_DIR / "FAHMYAR_TASK010_SOURCE_8PARTS.original.zip"
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert digest == "b9b4214bce839ce106b682bcb6ef4aa86ff9450e707a361d4532a86d41e11124"


def test_extracted_source_parts_match_original_uploaded_archive_byte_for_byte():
    from zipfile import ZipFile

    archive = SOURCE_DIR / "FAHMYAR_TASK010_SOURCE_8PARTS.original.zip"
    expected = {
        "PART_1.txt", "PART_2A.txt", "PART_2A_R1.txt", "PART_2B-1.txt",
        "PART_2B-2.txt", "PART_2C-1.txt", "PART_2C-2.txt", "PART_2C-3.txt",
    }
    with ZipFile(archive) as source_zip:
        files = {
            name.rsplit("/", 1)[-1]: source_zip.read(name)
            for name in source_zip.namelist()
            if name.endswith(".txt")
        }
    assert set(files) == expected
    for name, original_bytes in files.items():
        assert (SOURCE_DIR / name).read_bytes() == original_bytes
