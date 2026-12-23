import json

from conftest import make_record, write_ledger
from rattle_lab import gates


def test_g0_fails_then_passes(tmpdata):
    assert gates.g0(tmpdata / "ledger", tmpdata)
    (tmpdata / "toolchain" / "hashes.json").write_text(json.dumps({k: "c" * 64 for k in ("rattle_sha256", "antt_sha256", "antt_core_sha256")}))
    recs = [make_record(kind="toolchain.bootstrap", task="OR-T014")]
    recs += [make_record(kind=k, task="OR-T016") for k in ("toolchain.smoke.cat", "toolchain.smoke.antt", "toolchain.smoke.rattle-help", "toolchain.smoke.x86-run")]
    recs += [make_record(kind="selftest.sandbox", task="OR-T006", sandbox={"profile": "bwrap+mem15"})]
    write_ledger(tmpdata, recs)
    (tmpdata / "corpus" / "manifest.v1.jsonl").write_text("".join(json.dumps({"build_status": "unknown"}) + "\n" for _ in range(151)))
    assert gates.g0(tmpdata / "ledger", tmpdata) == []


def test_g4(tmpdata):
    assert gates.g4(tmpdata / "ledger")
    write_ledger(tmpdata, [make_record(project="RL", task="RL-T010", kind="rl.oracle.native", exit_code=255, metrics={"frames_sha256": gates.FRAMES})])
    assert gates.g4(tmpdata / "ledger") == []


def test_status_renders(tmpdata):
    s = gates.status(tmpdata / "ledger", tmpdata)
    assert "| G0 | FAIL |" in s and "Heavy-lane OOMs" in s
