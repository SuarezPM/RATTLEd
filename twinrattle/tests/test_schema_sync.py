from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_case_result_schema_equals_sdd():
    a = ROOT / "sdd/specs/002-twinrattle/contracts/tr-case-result.schema.json"
    b = Path(__file__).resolve().parents[1] / "src/twinrattle/schemas/tr-case-result.schema.json"
    assert a.read_bytes() == b.read_bytes()
