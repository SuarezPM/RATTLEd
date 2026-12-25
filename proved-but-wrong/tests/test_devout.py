"""PB-T009: exact names from the real .dev fixtures (tests/fixtures/dev, collected by PB-T008)."""
from pathlib import Path

from pbw import devout

F = Path(__file__).parent / "fixtures/dev"


def p(name):
    return devout.parse((F / f"{name}.txt").read_text())


def test_clean():
    r = p("a-clean")
    assert r["passed"] and r["errors"] == [] and r["open_goals"] == []


def test_broken_answer():
    e = p("b-broken-answer")["errors"]
    assert len(e) == 1 and e[0]["file"] == "proofs/Lib.antt" and e[0]["line"] == 28 and e[0]["message"].startswith("computed as far as they go")


def test_extra_ensures_missing_field():
    e = p("c-extra-ensures")["errors"]
    assert e[0]["missing_fields"] == ["returns-clause-extra"] and e[0]["line"] == 22


def test_clause_type_error():
    e = p("d-clause-type-error")["errors"]
    assert e[0]["file"] == "src/lib.rt" and e[0]["line"] == 45 and "not a constructor" in e[0]["message"]


def test_open_goals():
    r = p("e-open-goal")
    names = [(g["function"], g["name"], g["line"]) for g in r["open_goals"]]
    assert names == [("max", "returns", 29), ("max", "returns-clause-extra", 29)]
    g = r["open_goals"][1]
    assert g["statement"].startswith("⟦result ≡ 0⟧")
    assert any(f.startswith("ranges-if-x-y") for f in g["facts"])
    assert "from Rattle.a.crate.needs use max-returns-goal" in g["paste_text"] and "max-returns known = grind_qf" in g["paste_text"]


def test_tactic_open_goals():
    """Crates with a default tactic word the open-goal error differently (real output, coilback + probes)."""
    r = devout.parse((F / "f-tactic-open.txt").read_text())
    probes = {g["function"] for g in r["open_goals"] if g["name"] == "returns-clause-pbw_probe"}
    assert "base64-symbol" in probes and len(probes) > 5
    assert all(e["function"] for e in r["errors"] if "has goals" in e["message"])


def test_a_change_that_does_not_compile_was_not_judged():
    head = "error: {}\n  --> {}:20:5\n"
    assert not devout.judged(devout.parse(head.format("expected `bool`, found `Option<usize>`", "../akashi+/src/parser.rt")))
    assert not devout.judged(devout.parse("error: no function's name starts with `cbor-width`\n"))
    assert devout.judged(devout.parse(head.format("`f` has goals that its tactic doesn't prove", "src/lib.rt")))
    assert devout.judged(devout.parse(head.format("expected type `0 < 10`", "proofs/Lib.antt")))
