"""TR-T012: the reference suite (rattle/rattle/reference/tests/programs) through oracles C and I.

R (stage 0, `rattle/rattle/reference/stage0/stage0.sh`) is the heavy-lane part and comes after G1. Each case is
compared with its `//=` lines the way run.sh's `compare` does (all whitespace ignored). A case that C refuses
(the batch crate does not build) is moved out of the batch and recorded as refused; the rest are rebuilt.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import batch, build_c, build_mir, execute

H = build_mir.RATTLE_DIR / "reference" / "tests"


def programs() -> list[Path]:
    return sorted((H / "programs").glob("*/*.rt"))


def expected(p: Path) -> str:
    return " ".join(l[3:].strip() for l in p.read_text().splitlines() if l.startswith("//= "))


def same(a: str, b: str) -> bool:
    return re.sub(r"\s+", "", a) == re.sub(r"\s+", "", b)


def run(work: Path, out: Path, interpret: bool = True) -> list[dict]:
    work.mkdir(parents=True, exist_ok=True)
    rows = {}
    progs = []
    for p in programs():
        rel = str(p.relative_to(H / "programs"))
        if "declared" in p.read_text():
            rows[rel] = {"case": rel, "C": {"refused": "uses helpers/declared (D-TR-02)"}, "I": {"refused": "uses helpers/declared (D-TR-02)"}}
        else:
            progs.append(p)
    # C: build the batch; move the cases that the compiler refuses out, and build again
    batch_progs = list(progs)
    for _ in range(10):
        main = batch.generate(batch_progs, H / "helpers", work)
        r = build_c.build(main, work / "program_c")
        if r.returncode == 0:
            break
        bad = {int(i) for i in re.findall(r"cases/case(\d+)(?:\.rt|/)", r.stderr)}
        if not bad:
            raise RuntimeError("batch refused with no case named:\n" + r.stderr[-1500:])
        for i in sorted(bad, reverse=True):
            p = batch_progs.pop(i)
            rel = str(p.relative_to(H / "programs"))
            msg = next((l for l in r.stderr.splitlines() if l.startswith("error")), "")
            rows[rel] = {"case": rel, "C": {"refused": msg[:300]}}
    for i, p in enumerate(batch_progs):
        rel = str(p.relative_to(H / "programs"))
        o = execute.run_binary(work / "program_c", batch.selector(i), timeout=60)
        got = f"{o['stdout_excerpt']} returns {o['status']}" if o["status"] is not None else o["stdout_excerpt"] + (" timeout" if o["timeout"] else f" signal {o['signal']}")
        rows.setdefault(rel, {"case": rel})["C"] = {**o, "trace": got, "match": same(got, expected(p))}
    # I: per-case MIR of the same batch, interpreted with seed 0
    if interpret:
        libs = build_mir.library(work)
        for i, mir, err in build_mir.per_case(work, len(batch_progs)):
            p = batch_progs[i]
            rel = str(p.relative_to(H / "programs"))
            if mir is None:
                rows[rel]["I"] = {"refused": err[-300:]}
                continue
            r = build_mir.interpret(libs, mir, work / f"out{i}.txt")
            got = " ".join(r["stdout"].decode("utf-8", "replace").split() + r["ended"].replace("returned", "returns").split())
            rows[rel]["I"] = {"rc": r["rc"], "trace": got, "stderr": r["stderr"][-300:], "match": same(got, expected(p))}
    for p in programs():
        rel = str(p.relative_to(H / "programs"))
        rows[rel]["expected"] = expected(p)
        if "I" not in rows[rel]:
            rows[rel]["I"] = {"refused": "not run: the shared front end refused it in C"}
    res = [rows[k] for k in sorted(rows)]
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in res) + "\n")
    return res


def run_r(work: Path, out: Path, jobs: int = 4, job_memory: int = 6) -> list[dict]:
    """TR-T012, oracle R: every reference program (helpers/declared included: stage0 accepts it) in one stage0 batch."""
    from . import build_r
    progs = programs()
    batch.generate(progs, H / "helpers", work)
    res = build_r.build(work, work / "work", jobs, job_memory)
    rows = []
    for i, p in enumerate(progs):
        rel = str(p.relative_to(H / "programs"))
        if res["rc"] != 0:
            rows.append({"case": rel, "R": {"refused": res["stderr"][-300:]}})
            continue
        o = execute.run_binary(work / "program_r", batch.selector(i), timeout=60)
        got = f"{o['stdout_excerpt']} returns {o['status']}" if o["status"] is not None else o["stdout_excerpt"] + (" timeout" if o["timeout"] else f" signal {o['signal']}")
        skipped = [l for l in res["skipped_cases"] if f"cases::case{i}::" in l]
        rows.append({"case": rel, "R": {**o, "trace": got, "match": same(got, expected(p)), "skipped": skipped}, "expected": expected(p)})
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    (out.parent / "reference.r.build.json").write_text(json.dumps({k: v for k, v in res.items() if k != "stderr"}, indent=1))
    return rows
