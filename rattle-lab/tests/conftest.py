import json

import pytest

from rattle_lab import run, ulid


def make_record(project="OR", task="OR-T005", kind="selftest", exit_code=0, **kw):
    r = {"run_id": ulid.new(), "project": project, "task_id": task, "kind": kind, "started_at": "2026-12-20T00:00:00Z",
         "ended_at": "2026-12-20T00:00:01Z", "wall_s": 1.0, "argv": ["true"], "cwd": "/", "lane": "light",
         "sandbox": {"profile": "none"}, "toolchain": {"rattle_commit": "3237c1496", "rattle_sha256": "a" * 64},
         "inputs": [], "exit_code": exit_code, "outputs": [], "verdict": "n/a"}
    r.update(kw)
    return r


@pytest.fixture
def tmpdata(tmp_path, monkeypatch):
    for sub in ("ledger", "findings", "drafts", "toolchain", "corpus", "locks"):
        (tmp_path / sub).mkdir()
    return tmp_path


def write_ledger(d, recs):
    for r in recs:
        with open(d / "ledger" / f"{r['project']}.jsonl", "a") as fh:
            fh.write(json.dumps(r) + "\n")
