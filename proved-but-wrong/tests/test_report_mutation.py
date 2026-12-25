import json

from pbw import mutate, report


def test_latest_nonempty_run_wins_and_counts(tmp_path):
    a = tmp_path / "mutants.v1.a.jsonl"
    b = tmp_path / "mutants.v1.b.jsonl"
    a.write_text(json.dumps({"entry": "ce:x", "rows": [{"status": "killed"}]}) + "\n"
                 + json.dumps({"entry": "ce:y", "rows": [{"status": "killed"}]}) + "\n")
    b.write_text(json.dumps({"entry": "ce:x", "rows": [{"status": "survived", "tests": "fail"},
                                                      {"status": "survived", "tests": "pass"},
                                                      {"status": "killed"}]}) + "\n"
                 + json.dumps({"entry": "ce:y", "rows": []}) + "\n")
    r = report.mutation([a, b], tmp_path / "out.json")
    assert r["entries"] == 2
    assert r["mutants"] == 4
    assert r["killed"] == 2
    assert r["survived"] == {"tests_fail": 1, "tests_pass": 1, "no_witness": 0}
    assert r["per_entry"]["ce:x"]["mutants"] == 3
    assert json.loads((tmp_path / "out.json").read_text())["mutants"] == 4


def test_changes_that_the_prover_never_judged_count_nowhere(tmp_path):
    rows = [{"mutant_id": "a", "status": "killed"}, {"mutant_id": "b", "status": "killed"}, {"mutant_id": "c", "status": "not-judged"}, {"mutant_id": "d", "status": "survived"}]
    (tmp_path / "s.jsonl").write_text(json.dumps({"entry": "e", "rows": rows}) + "\n")
    (tmp_path / "n.jsonl").write_text(json.dumps({"entry": "e", "mutant_id": "b"}) + "\n")
    r = report.mutation([tmp_path / "s.jsonl"], tmp_path / "o.json", tmp_path / "n.jsonl")
    assert (r["mutants"], r["killed"], r["not_judged"]) == (2, 1, 2)


def test_a_change_inside_a_proof_is_no_change_of_the_program(tmp_path):
    src = "fn f(n: u32) -> u32 {\n    prove! { (1 ≤ n) × { n < 2 } };\n    // }\n    let a = n + 1;\n    a\n}\n"
    lines = lambda **k: {m.line for m in mutate.candidates(src, **k)}
    assert 2 in lines(proofs=True) and lines() and 2 not in lines()
    rows = [{"mutant_id": "a", "status": "killed"}, {"mutant_id": "b", "status": "killed"}]
    (tmp_path / "s.jsonl").write_text(json.dumps({"entry": "e", "rows": rows}) + "\n")
    (tmp_path / "p.jsonl").write_text(json.dumps({"entry": "e", "mutant_id": "b"}) + "\n")
    r = report.mutation([tmp_path / "s.jsonl"], tmp_path / "o.json", None, tmp_path / "p.jsonl")
    assert (r["mutants"], r["killed"], r["in_proofs"]) == (1, 1, 1)
