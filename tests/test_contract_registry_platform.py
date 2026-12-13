from pathlib import Path

from fahmyar_core.contracts import _sha256 as runtime_source_hash
from tools.extract_operation_contracts import _sha256 as extractor_source_hash


def test_source_hashes_are_stable_across_lf_and_crlf(tmp_path: Path):
    source = b"def sample():\n    return 42\n"
    path = tmp_path / "sample.py"

    path.write_bytes(source)
    expected = runtime_source_hash(path)
    assert extractor_source_hash(path) == expected

    path.write_bytes(source.replace(b"\n", b"\r\n"))
    assert runtime_source_hash(path) == expected
    assert extractor_source_hash(path) == expected

    path.write_bytes(source.replace(b"\n", b"\r"))
    assert runtime_source_hash(path) == expected
    assert extractor_source_hash(path) == expected
