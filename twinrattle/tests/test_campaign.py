"""TR-T028: the two-lane runner (sources with the reference R; sources without) and its crash consistency."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from twinrattle import campaign

OUT = {"built": True, "status": 0, "signal": None, "timeout": False, "stdout_sha256": "a"}


def row(source, seed):
    return {"source": source, "origin": {"generator": "g", "seed": seed}, "C": dict(OUT), "X": dict(OUT),
            "I": [{"seed": 0, "kind": "normal", "stdout_sha256": "a", "status": 0}], "cpu_s": 1800.0}


@pytest.fixture
def stub(monkeypatch):
    monkeypatch.setattr(campaign, "run_gap", lambda g, s, w: row(f"gap:{g}", s))
    monkeypatch.setattr(campaign, "run_random", lambda t, s, w: {**row("random-whole", s), "skipped_R": True})
    seen = []

    def r_batch(rows, work):
        seen.append(rows[0]["source"])
        for r in rows:
            r["R"] = dict(OUT)
        return 0.0
    monkeypatch.setattr(campaign, "r_batch", r_batch)
    return seen


def go(tmp_path, sources):
    plan = {"seed": 10, "batch": 2, "sources": sources}
    with ThreadPoolExecutor(2) as pool:
        campaign.run(plan, tmp_path, tmp_path / "o.jsonl", tmp_path / "m.json", pool)
    return [json.loads(l) for l in (tmp_path / "o.jsonl").read_text().splitlines()], json.loads((tmp_path / "m.json").read_text())


def test_budgets_seeds_and_no_reference_sources(stub, tmp_path):
    rows, m = go(tmp_path, {"gap:linear": 2, "gap:float": 1, "random-whole": 2})
    assert set(stub) == {"gap:linear"}  # stage0 has no floats or threads
    for s, n in (("gap:linear", 4), ("gap:float", 2), ("random-whole", 4)):
        assert sorted(r["origin"]["seed"] for r in rows if r["source"] == s) == list(range(10, 10 + n))
        assert m[s]["next_seed"] == 10 + n and m[s]["tried"] == n
    assert {r["class"] for r in rows if r["source"] == "gap:float"} == {"reference-skipped"}


def test_reference_runs_beside_the_other_lane(stub, tmp_path, monkeypatch):
    other = threading.Event()
    monkeypatch.setattr(campaign, "run_random", lambda t, s, w: (other.set(), {**row("random-whole", s), "skipped_R": True})[1])
    ok = []
    monkeypatch.setattr(campaign, "r_batch", lambda rows, w: (ok.append(other.wait(5)), 0.0)[1])
    go(tmp_path, {"gap:linear": 1, "random-whole": 1})
    assert ok == [True]


def test_a_failed_batch_keeps_its_seeds(stub, tmp_path, monkeypatch):
    def boom(rows, work):
        raise RuntimeError("killed")
    monkeypatch.setattr(campaign, "r_batch", boom)
    with pytest.raises(RuntimeError):
        go(tmp_path, {"gap:linear": 1, "random-whole": 1})
    m = json.loads((tmp_path / "m.json").read_text())
    assert m.get("gap:linear", {"next_seed": 10})["next_seed"] == 10
    assert m["random-whole"]["next_seed"] == 12


def test_official_programs_are_a_finite_source_with_absolute_seeds(tmp_path, monkeypatch):
    monkeypatch.setattr(campaign.sources, "official", lambda: [f"p{i}" for i in range(5)])
    monkeypatch.setattr(campaign, "run_official", _fake_official)
    metrics = tmp_path / "m.json"
    with ThreadPoolExecutor(2) as pool:
        for _ in range(2):  # the second run finds the list done and adds nothing
            campaign.run({"seed": 1000, "batch": 3, "sources": {"official": 9}}, tmp_path, tmp_path / "o.jsonl", metrics, pool)
    rows = [json.loads(l) for l in (tmp_path / "o.jsonl").read_text().splitlines()]
    assert [r["origin"]["path"] for r in rows] == ["p0", "p1", "p2", "p3", "p4"]
    assert json.loads(metrics.read_text())["official"]["tried"] == 5


def _fake_official(path, work):
    same = {"built": True, "status": 0, "signal": None, "timeout": False, "stdout_sha256": "a"}
    return {"source": "official", "origin": {"path": path}, "C": dict(same), "I": [{"seed": 0, "kind": "normal", "stdout_sha256": "a", "status": 0}],
            "skipped_R": True, "cpu_s": 1.0}


@pytest.mark.parametrize("ended,want", [
    ("returned 7", ("normal", 7, None)),
    ("exited with status 3", ("normal", 3, None)),
    ("exited with status 2\n  thread 0, in std::os::linux::exit_group at [1]: an assignment\n  thread 0, in cases::main at [1]: a call", ("normal", 2, None)),
    ("exited with status 2\n  interpreting this asks for more", ("limit", None, None)),
    ("aborted: UserAbort\n  thread 0, in core::panicking::report at [5]: an abort", ("abort", None, 4)),
    ("aborted: TypeOverflow\n  thread 0, in cases::main at [1]: a call", ("abort", None, 5)),
    ("faulted: DataRace\n  thread 1, in cases::f at [2]: a write", ("ub", None, None)),
    ("needs a system call that the interpreter doesn't have", ("limit", None, None)),
    ("returned 0\n  interpreting this asks for a larger block of memory than `--max-interpreted-block-bytes` allows", ("limit", None, None)),
    ("timeout", ("limit", None, None)),
    ("", ("limit", None, None)),
])
def test_interpreter_endings(ended, want):
    assert campaign.ending(ended) == want


def test_a_crash_of_rustc_is_not_a_refusal_by_rattle(monkeypatch, tmp_path):
    """69 programs whose twin overflows rustc's own stack were labelled `rejected-by-C`, though Rattle had built them."""
    from twinrattle import campaign
    monkeypatch.setattr(campaign.random_src, "generate", lambda seed, topic: "")
    crash = "note: rustc unexpectedly overflowed its stack! this is a bug"
    monkeypatch.setattr(campaign.random_src, "prune", lambda text, w: {"ok": False, "side": "X", "error": crash, "rounds": 3})
    r = campaign.run_random("names", 1, tmp_path)
    r["batch_id"] = "TR-BATCH-1"
    r.pop("cpu_s")
    out = campaign._finish(r, None)
    assert out["class"] == "rejected-by-X" and out["C"]["built"] and crash in out["X"]["refusal"]
