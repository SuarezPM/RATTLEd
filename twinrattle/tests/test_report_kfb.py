import json

from twinrattle import report


def item(root, i, **k):
    d = root / i
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps({"kfb_id": i, "quote": "q | r", "detected_by": [], "expected_detection": "C≠X", **k}))


def test_counts_by_group_and_a_reason_for_each_item_left(tmp_path):
    r = tmp_path / "items"
    item(r, "KFB-001", status="reproduced", detected_by=["C≠X"], outcomes={"C": {"status": 1}, "X": {"status": 2}})
    item(r, "KFB-002", status="not-reproduced", outcomes={"C": {"refused": "error: no"}, "X": {"status": 2}})
    item(r, "KFB-003", status="not-reproduced", outcomes={"C": {"status": 2}, "X": {"status": 2}})
    item(r, "KFB-004", status="not-expressible", not_expressible="harness only")
    item(r, "KFB-R01", status="reproduced", expected_detection="R≠C", detected_by=["R≠C"], outcomes={"C": {"status": 1}, "R": {"refused": "x"}})
    item(r, "KFB-N01", status="todo", expected_detection="R≠C", outcomes={"C": {"status": 1}})
    item(r, "KFB-R02", status="not-reproduced", expected_detection="R≠C", outcomes={"C": {"status": 1}, "R": {"refused": "cases::case1::main: no such method"}})
    s = report.kfb(r, tmp_path / "out")
    assert s["groups"]["threat model"] == {"items": 4, "reproduced": 1, "not-reproduced": 2, "not-expressible": 1, "todo": 0}
    assert s["detected_by"] == {"C≠X": 1, "C-refuses": 0, "X-refuses": 0, "R≠C": 1} and s["items"] == 7 and not s["complete"]
    md = (tmp_path / "out" / "kfb.md").read_text()
    assert "for another reason: cases::case1::main: no such method" in md and "C refuses the case: error: no" in md and "all runs agree" in md and "harness only" in md and "q \\| r" in md
    assert r"threat model & 4 & 1 & 2 & 1 \\" in (tmp_path / "out" / "tab-kfb.tex").read_text()


def test_coverage_counts_what_each_oracle_took(tmp_path):
    ok = {"built": True, "status": 1}
    rows = [{"source": "s", "C": ok, "I": [{"kind": "normal"}], "X": ok, "R": ok, "class": "agree", "batch_id": "B1"},
            {"source": "s", "C": ok, "I": [{"kind": "limit"}], "X": ok, "R": {**ok, "refusal": "skipped: x"}, "class": "reference-skipped", "batch_id": "B1"},
            {"source": "s", "C": {"built": False}, "I": [{"kind": "limit"}], "class": "rejected-by-C", "batch_id": "B2"}]
    t = report.coverage_rows(rows)
    assert t == {"s": {"programs": 3, "C": 2, "I": 1, "X": 2, "R": 1, "R asked": 2, "all three": 1}}
    assert report.three_way(rows) == ("B1", 1)


def test_the_pilot_is_a_seeded_sample(tmp_path):
    for i in range(20):
        item(tmp_path, f"KFB-{i:03d}", status="reproduced" if i % 2 else "not-reproduced")
    a = report.pilot(tmp_path, 7)
    assert a == report.pilot(tmp_path, 7) and len(a["items"]) == 10 and a["rediscovered"] == sum(int(i[-3:]) % 2 for i in a["items"]) and a["items"] != report.pilot(tmp_path, 8)["items"]
