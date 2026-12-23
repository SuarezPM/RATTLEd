import json

import pytest

from pbw import triage


def lab(case, cls, rater="a", **k):
    return {"case": case, "class": cls, "rater": rater, "at": "2026-12-22T00:00:00Z", "note": "", **k}


def put(p, rows):
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return p


def mutant(goal, status="survived", tests="fail"):
    return {"mutant_id": "M-1", "op": "RVR", "line": 1, "original": "x", "replacement": "0", "goal": goal, "status": status, "tests": tests}


def test_the_queue_takes_an_entrys_last_run(tmp_path):
    a = put(tmp_path / "a", [{"entry": "ce:x@1", "rows": [mutant("old")]}])
    b = put(tmp_path / "b", [{"entry": "ce:x@1", "rows": [mutant("f"), mutant("f"), mutant("g", tests="pass"), mutant("h", status="killed")]}, {"entry": "ce:y@1", "rows": []}])
    assert {k: len(v) for k, v in triage.queue([a, b]).items()} == {"ce:x@1#f": 2}


def test_kappa_by_hand(tmp_path):
    # 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no: observed .7, chance .5, so .4
    rows = []
    for i, (x, y) in enumerate([("K2", "K2")] * 20 + [("K2", "none")] * 5 + [("none", "K2")] * 10 + [("none", "none")] * 15):
        rows += [lab(str(i), x), lab(str(i), y, "b")]
    ls = triage.labels(put(tmp_path / "l", rows))
    assert triage.kappa(ls, "a", "b") == {"n": 50, "agree": 35, "kappa": 0.4}
    assert triage.kappa(ls, "a", "c")["kappa"] is None


def test_a_disagreement_waits_until_it_is_settled(tmp_path):
    rows = [lab("1", "K2"), lab("1", "none", "b"), lab("2", "K3"), lab("2", "none")]
    m, left = triage.merged(triage.labels(put(tmp_path / "l", rows)))
    assert left == ["1"] and m["2"]["class"] == "none"
    m, left = triage.merged(triage.labels(put(tmp_path / "l", rows + [lab("1", "K2", triage.SETTLED)])))
    assert not left and m["1"]["class"] == "K2"
    with pytest.raises(ValueError):
        triage.labels(put(tmp_path / "l", [lab("1", "K9")]))


def test_every_defect_needs_a_deduplicated_finding(tmp_path):
    ls = put(tmp_path / "l", [lab("ce:x@1#f", "K2", finding_id="PB-F-0001"), lab("ce:x@1#g", "none")])
    with pytest.raises(ValueError, match="no Finding"):
        triage.defects(ls, tmp_path, tmp_path / "d")
    f = tmp_path / "PB-F-0001.json"
    f.write_text(json.dumps({"state": "minimized", "severity": "S3"}))
    with pytest.raises(ValueError, match="only minimized"):
        triage.defects(ls, tmp_path, tmp_path / "d")
    f.write_text(json.dumps({"state": "filed", "severity": "S3"}))
    (d,) = triage.defects(ls, tmp_path, tmp_path / "d")
    assert (d["defect_id"], d["class"], d["entry"], d["item"], d["status"]) == ("PB-D-1", "K2", "ce:x@1", "f", "filed")


def test_ac1_by_hand(tmp_path):
    rows = []
    for i, (x, y) in enumerate([("K2", "K2")] * 1 + [("K2", "none")] * 2 + [("none", "none")] * 7):
        rows += [lab(str(i), x), lab(str(i), y, "b")]
    ls = triage.labels(put(tmp_path / "l", rows))
    # agreement .8; share of K2 (3 + 1) / 20 = .2, chance 2 * .2 * .8 = .32, so (.8 - .32) / .68
    assert triage.ac1(ls, "a", "b") == round(0.48 / 0.68, 3)


def test_three_raters_and_their_majority(tmp_path):
    # two cases of three votes: 3 none; 2 K2 and 1 none. Agreement (1 + 1/3)/2 = 2/3, chance (4/6)² + (2/6)² = 5/9
    rows = [lab("ce:x@1#f", c, r, quote=f"q{r}") for r, c in zip("abc", ["none", "K2", "K2"])] + [lab("ce:x@1#g", "none", r, quote="") for r in "abc"]
    p = put(tmp_path / "l", rows)
    ls = triage.labels(p)
    assert triage.fleiss(ls, list("abc")) == 0.25
    f = triage.final(ls, list("abc"))
    assert (f["ce:x@1#f"]["class"], f["ce:x@1#f"]["votes"], f["ce:x@1#f"]["quote"]) == ("K2", "2/3", "qb") and f["ce:x@1#g"]["votes"] == "3/3"
    first = put(tmp_path / "first", [lab("ce:x@1#f", "K2", "agent-1")])
    with pytest.raises(ValueError, match="without a deduplicated"):
        triage.round2(p, first, tmp_path, list("abc"), tmp_path / "d")
