import json

import pytest

from pbw import tb

DOCS = "=== README.md ===\n`sort` is proved to return a permutation. It never panics. We plan to add trees."


def events(o) -> str:
    return json.dumps({"type": "text", "part": {"text": json.dumps(o)}})


def test_a_quote_that_is_not_in_the_documents_is_dropped():
    c = lambda q: {"quote": q, "kind": "functional", "basis": "proved", "about": "sort"}
    r = tb.read(events({"claims": [c("`sort` is proved to return a permutation."), c("`sort` is proved to be stable.")], "limits": ["Nothing is trusted."]}), DOCS)
    assert [x["quote"] for x in r["claims"]] == ["`sort` is proved to return a permutation."] and len(r["dropped"]) == 1 and r["dropped_limits"] == 1


def test_a_short_quote_counts_but_not_a_single_word():
    c = lambda q: {"quote": q, "kind": "no-panic", "basis": "stated", "about": "project"}
    assert [x["quote"] for x in tb.read(events({"claims": [c("never panics"), c("proved")], "limits": []}), DOCS)["claims"]] == ["never panics"]


def test_a_tool_call_is_no_answer():
    with pytest.raises(ValueError):
        tb.read(json.dumps({"type": "tool_use"}) + "\n" + events({"claims": [], "limits": []}), DOCS)


def test_quotes_of_one_sentence_are_one_claim():
    assert tb.same("It never panics", "it never panics, whatever the input") and not tb.same("It never panics", "It always ends")
    j = tb.joined({"a": [{"quote": "It never panics."}, {"quote": "It sorts."}], "b": [{"quote": "It never panics"}]})
    assert [sorted(x["by"]) for x in j] == [["a", "b"], ["a"]]


def test_coverage_comes_from_marks_clauses_and_gaps():
    f = lambda n, marks=(), kinds=(): {"name": n, "qualifiers": ["pub"], "marks": list(marks), "clauses": [{"kind": k} for k in kinds]}
    fs = [f("sort", ["total"], ["ensures"]), f("dump")]
    assert tb.coverage("functional", "sort", fs, {})[0] == "yes" and tb.coverage("functional", "project", fs, {})[0] == "partial"
    assert tb.coverage("totality", "dump", fs, {})[0] == "no" and tb.coverage("performance", "sort", fs, {})[0] == "no"
    assert tb.coverage("safety", "project", fs, {"axioms": ["x"]})[0] == "partial" and tb.coverage("safety", "project", fs, {"axioms": []})[0] == "yes"


def test_a_mark_on_the_crate_counts_for_each_of_its_functions(tmp_path):
    (tmp_path / "a" / "src").mkdir(parents=True)
    (tmp_path / "b" / "src").mkdir(parents=True)
    (tmp_path / "a" / "src" / "lib.rt").write_text('#![targets("x")]\n#![total]\nmod x;\n')
    (tmp_path / "b" / "src" / "main.rt").write_text("// #![total]\n#![never_panics]\nfn main() {}\n")
    f = lambda file: {"name": "f", "file": file, "qualifiers": ["pub"], "marks": [], "clauses": []}
    got = tb.with_crate_marks([f("a/src/x/y.rt"), f("b/src/main.rt"), f("c/src/lib.rt")], tmp_path)
    assert [g["marks"] for g in got] == [["total"], ["never_panics"], []]


def test_ratings_have_to_answer_each_claim_in_order():
    a = lambda i, v="yes": {"claim": i, "covered": v}
    assert len(tb.answers(events({"answers": [a("c0"), a("c3", "unclear")]}), ["c0", "c3"])) == 2
    for wrong in ([a("c0")], [a("c3"), a("c0")], [a("c0"), a("c3", "maybe")]):
        with pytest.raises(ValueError):
            tb.answers(events({"answers": wrong}), ["c0", "c3"])


def test_invariants_laws_and_theorems_are_found():
    rt = "ghost { from A use b };\npub struct D {\n    y: u16,\n    ghost valid: { c.IsDate y },\n}\nimpl PartialEq for J {\n    ghost eq = { t.same };\n    ghost laws = { record {\n        symm = x } };\n"
    assert tb.ghosts(rt) == ["ghost valid: { c.IsDate y }", "ghost eq = { t.same }", "ghost laws = { record { symm = x } }"]
    assert tb.theorems("pub a-b : (n : ℕ)\n    → n ≡ n\na-b n = refl\n\nhidden : ℕ\nabbrev pub f {ℓ} : ℕ\nf = 0\n") == ["a-b : (n : ℕ) → n ≡ n", "f {ℓ} : ℕ"]
