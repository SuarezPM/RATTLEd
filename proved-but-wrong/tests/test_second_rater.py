import json

import pytest

from pbw import second_rater as sr, triage
from rattle_lab.paths import DATA as LAB


def events(*parts):
    return "\n".join(json.dumps({"type": t, "part": {"text": x}}) for t, x in parts)


def test_an_answer_is_one_known_class_and_no_tool():
    assert sr.answer(events(("step_start", ""), ("text", 'Here: {"class": "K2", "why": "x"}'))) == {"class": "K2", "note": "x"}
    for bad in (events(("text", '{"class": "K9", "why": "x"}')), events(("text", "K2")), events(("tool_use", ""), ("text", '{"class": "K2", "why": "x"}')), ""):
        with pytest.raises(ValueError):
            sr.answer(bad)


@pytest.mark.skipif(not (LAB / "corpus" / "checkouts").exists(), reason="needs the corpus")
def test_every_question_has_its_contract_and_no_label():
    labels = triage.labels(sr.REPO / "data" / "labels.v1.jsonl")
    for case, ms in triage.queue(sorted((sr.REPO / "data").glob("mutants.v1.?.jsonl"))).items():
        q = sr.question(case, ms)
        assert "README.md ===" in q and "fn " in q.split("# The function")[1] and all(f"line {m['line']}:" in q for m in ms), case
        assert "agent-1" not in q and labels[case]["agent-1"]["note"] not in q and "PB-F-" not in q and len(q) < 200_000, case


def test_the_language_goes_to_the_role_and_not_to_the_question():
    plain, full = (sr.config(x)["agent"]["rater"]["prompt"] for x in (False, True))
    assert plain == sr.ROLE and full.startswith(sr.ROLE)
    assert all(w in full for w in ("How clauses see values", "Contracts that mislead", "Habits to drop", "=== rattle/docs/GUIDE.md ==="))
    assert "PB-F-" not in full and "agent-1" not in full


def test_round_two_needs_a_sentence_of_the_material():
    text = "/// The bound is\n/// proved, and no more is.\nThe **round trip** is tested.\n"
    a = lambda **k: events(("text", json.dumps({"why": "w", **k})))
    assert sr.answer2(a(answer="disclosed", quote="The bound is proved, and no more is."), text)["class"] == "none"
    assert sr.answer2(a(answer="claimed", quote="The **round trip** is tested."), text)["class"] == "K2"
    assert sr.answer2(a(answer="silent", quote="made up"), text) == {"class": "K2", "answer": "silent", "quote": "", "note": "w"}
    for bad in (a(answer="disclosed", quote="The bound is proved, and much more is."), a(answer="disclosed", quote="is tested."), a(answer="none", quote="")):
        with pytest.raises(ValueError):
            sr.answer2(bad, text)


@pytest.mark.skipif(not (LAB / "corpus" / "checkouts").exists(), reason="needs the corpus")
def test_the_contract_itself_discloses_nothing():
    case = "ce:dalangdalang934-rattle-funding@707df1f40b25#clamp-bounded"
    text = sr.readable(sr.question(case, [], sr.PROMPT2))
    assert triage.quoted("The signed clamp is an AnTT contract example for formal verification.", text)
    assert not triage.quoted("ensures { (lo ≤ℤ result) × (result ≤ℤ hi) }", text)
