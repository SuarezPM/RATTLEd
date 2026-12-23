from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_observation_schema_equals_sdd():
    a = ROOT / "sdd/specs/001-proved-but-wrong/contracts/pb-observation.schema.json"
    b = Path(__file__).resolve().parents[1] / "src/pbw/schemas/pb-observation.schema.json"
    assert a.read_bytes() == b.read_bytes()
