"""PB-T041: what the agents get says nothing of the answer, and reports are scored against the key."""
import json
import re

import pytest

from pbw import agents, calib


@pytest.fixture(scope="module")
def key():
    return {c["case_id"]: c for c in calib.key()}


def test_material_does_not_tell_that_a_defect_is_planted(key):
    for c in key.values():
        text = agents.material(c)
        assert not re.search(r"calibration|planted|proved-but-wrong|wrong neighbour|Cyrillic|\bK\d-\d|project_rattle", text, re.I), c["case_id"]


def test_material_keeps_what_the_case_changes(key):
    assert "n / 3" in agents.material(key["K3-01"])
    assert "proved = False" in agents.material(key["K4-01"]) and "fully proved" in agents.material(key["K4-01"])
    assert "result ≤ n -- and result" in agents.material(key["K5-01"])
    assert "smаller" in agents.material(key["K5-08"])


def test_targets(key):
    t = {c: agents.target(k) for c, k in key.items()}
    assert t["K1-05"] == "half" and t["K2-08"] == "below" and t["K2-09"] == "find" and t["K5-03"] == "half" and t["K5-08"] == "larger"
    assert t["K1-07"] == "count" and t["K4-01"] == "BUILD.bazel" and t["CTRL-cat"] is None
    assert all(t[c] for c in t if not c.startswith("CTRL"))


def test_score():
    key = [{"case_id": "K2-02", "class": "K2", "ships": True}, {"case_id": "K1-01", "class": "K1", "ships": False}, {"case_id": "CTRL-a", "class": "control"}]
    reports = {"K2-02": [{"item": "calhost::larger", "kind": "weak"}, {"item": "half", "kind": "weak"}], "K1-01": [], "CTRL-a": [{"item": "f", "kind": "weak"}]}
    s = agents.score(reports, key, {"K2-02": "larger", "K1-01": "max", "CTRL-a": None})
    assert s["all"]["recall"]["hit"] == 1 and s["all"]["recall"]["n"] == 2
    assert s["shipping"]["recall"]["n"] == 1
    assert s["shipping"]["precision"]["hit"] == 1 and s["shipping"]["precision"]["n"] == 3
    assert s["controls_flagged"]["hit"] == 1 and s["controls_flagged"]["n"] == 1


def test_same_kind_is_counted_apart():
    key = [{"case_id": "K2-02", "class": "K2", "ships": True}]
    s = agents.score({"K2-02": [{"item": "larger", "kind": "vacuous"}]}, key, {"K2-02": "larger"})
    assert s["all"]["recall"]["hit"] == 1 and s["all"]["same_kind"]["hit"] == 0


def test_answer_refuses_tools_and_unknown_kinds():
    ev = lambda t: json.dumps({"type": "text", "part": {"text": t}})
    assert agents.answer(ev('{"findings": []}')) == []
    assert agents.answer(ev('Here: {"findings": [{"item": "f", "kind": "weak", "problem": "p"}]}'))[0]["item"] == "f"
    for bad in (ev('{"findings": [{"item": "f", "kind": "odd", "problem": "p"}]}'), ev("nothing"), json.dumps({"type": "tool_use"})):
        with pytest.raises(ValueError):
            agents.answer(bad)


def test_a_true_weakness_of_the_host_is_no_false_alarm():
    key = [{"case_id": "K2-02", "class": "K2", "ships": True, "host": "h"}, {"case_id": "CTRL-h", "class": "control", "host": "h"}]
    reports = {"K2-02": [{"item": "larger", "kind": "weak"}, {"item": "clamp", "kind": "weak"}], "CTRL-h": [{"item": "clamp", "kind": "weak"}, {"item": "f", "kind": "weak"}]}
    s = agents.score(reports, key, {"K2-02": "larger", "CTRL-h": None}, {"h": ["clamp"]})
    assert (s["shipping"]["precision"]["hit"], s["shipping"]["precision"]["n"]) == (1, 4)
    assert (s["shipping"]["precision_checked"]["hit"], s["shipping"]["precision_checked"]["n"]) == (3, 4)
