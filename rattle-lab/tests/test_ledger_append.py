import json
import threading

import pytest

from conftest import make_record
from rattle_lab import ledger, ulid


def test_ulid_monotonic_and_format():
    ids = [ulid.new() for _ in range(1000)]
    assert ids == sorted(ids) and len(set(ids)) == 1000
    assert all(len(i) == 26 for i in ids)


def test_append_validates_and_locks(tmp_path):
    f = tmp_path / "OR.jsonl"
    ts = [threading.Thread(target=lambda: [ledger.append(make_record(), f) for _ in range(50)]) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    lines = f.read_text().splitlines()
    assert len(lines) == 200 and all(json.loads(x)["project"] == "OR" for x in lines)
    with pytest.raises(ValueError):
        ledger.append(make_record(exit_code="weird"), f)


def test_verify_detects_corruption(tmp_path):
    d = tmp_path / "ledger"
    d.mkdir()
    ledger.append(make_record(), d / "OR.jsonl")
    assert ledger.verify(d) == []
    with open(d / "OR.jsonl", "a") as fh:
        fh.write('{"run_id": "broken"}\n')
    assert ledger.verify(d)
