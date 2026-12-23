import json

from pbw import report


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
