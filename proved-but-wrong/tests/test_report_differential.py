import json

from pbw import report


def test_rows_controls_and_what_the_standard_leaves_open(tmp_path):
    d = tmp_path / "diff"
    (d / "planted").mkdir(parents=True)
    (d / "a.json").write_text(json.dumps({"pair": "a↔R_1", "entry": "ce:a@1", "seed": 1, "cases": 100000, "labels": {"range": 5}}))
    (d / "b.json").write_text(json.dumps({"pair": "b↔R", "entry": "ce:b@1", "seed": 1, "cases": 200, "labels": {"value": 2, "pad-count": 1}}))
    (d / "c.json").write_text(json.dumps({"pair": "c↔R", "entry": "ce:a@1", "seed": 1, "cases": 100000, "disagreements": 0}))
    (d / "planted" / "a.json").write_text(json.dumps({"planted": 4, "seen": 3}))
    r = report.differential(d, tmp_path / "o.json", tmp_path / "o.tex")
    assert (r["pairs"], r["entries"], r["entries_with_disagreement"], r["planted"], r["seen"], r["pb_sc_005"]) == (3, 2, 1, 4, 3, False)
    a, b, _ = r["rows"]
    assert (a["disagreements"], a["left_open"]) == (0, {"range": 5}) and abs(a["upper"] - 3e-5) < 1e-6
    assert (b["disagreements"], b["labels"], b["upper"]) == (2, {"value": 2}, None)
    assert r"a & R\_1 & 0 & 5 & 3/4 \\" in (tmp_path / "o.tex").read_text()
