import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CAT = json.loads((Path(__file__).resolve().parents[1] / "src/pbw/lint/catalogue.json").read_text())


def test_ids_complete():
    assert [d["id"] for d in CAT] == [f"D{i:02d}" for i in range(1, 29)]


def test_doc_lines_match_threat_model():
    lines = (ROOT / "rattle/rattle/docs/THREAT_MODEL_DETAILS.md").read_text().splitlines()
    for d in CAT:
        if d["source"] == "TM":
            assert d["anchor"] in lines[d["doc_line"] - 1], (d["id"], d["doc_line"])
