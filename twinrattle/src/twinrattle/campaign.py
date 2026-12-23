"""TR-T027 campaign runner (TR-FR-007): sources with CPU-hour budgets and seeds; every case through C (build + sandboxed
run), I (`rattle mir` + `interpret`) and X (rustc twin) where it applies, and the single-file `gap:*` cases also through
the reference R, batched ≤ 255 per stage0 build (data/cost-model.json: JOBS 8, JOB_MEMORY 4). One CaseResult row per case
(schemas/tr-case-result.schema.json) in data/campaigns.jsonl, and per-source metrics (tried, both-accept, ub-tainted,
divergences, CPU-h) in data/campaigns.metrics.json.

Usage: python -m twinrattle.campaign PLAN.json WORK  — PLAN: {"seed": N, "sources": {"gap:linear": cpu_hours, ...}}"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import resource
import subprocess
import sys
import threading
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from rattle_lab import ulid

from . import batch, build_c, build_mir, build_r, classify, execute, random_src, sources
from .gens.say import to_x
from .kfb import make_twin

ROOT = Path(__file__).resolve().parents[2]
# stage0 leaves out float operations (SIGTRAP) and has no MIR for std::thread's items (its build fails): TR-T028 triage.
NO_REFERENCE = {"gap:float", "gap:threads"}
RUN_ID = os.environ.get("LAB_RUN_ID") or ulid.new()


def needs_reference(source: str) -> bool:
    return source.startswith("gap:") and source not in NO_REFERENCE


def _cpu() -> float:
    u, c = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime + c.ru_utime + c.ru_stime


def _out(o: dict | None, built: bool = True) -> dict:
    if o is None:
        return {"status": None, "built": built}
    d = {"built": built, "status": o.get("status"), "signal": o.get("signal"), "timeout": bool(o.get("timeout"))}
    if o.get("stdout_sha256"):
        d["stdout_sha256"] = o["stdout_sha256"]
    return d


def ending(ended: str) -> tuple[str, int | None, int | None]:
    """(kind, status, signal) of the interpreter's report (compiler/interpreter/src/outcome.rt; a trace follows an
    exit, an abort or a fault). A panic is the SIGILL of a compiled program, the other aborts its SIGTRAP. Any other ending, or a note
    after a normal one, tells of a limit of the interpreter: no verdict."""
    m = re.fullmatch(r"(?:returned|exited with status) (\d+)(?:\n  thread \d+, in .*)*", ended)
    if m:
        return "normal", int(m[1]) & 255, None
    if ended.startswith("aborted: "):
        return "abort", None, 4 if ended.startswith("aborted: UserAbort") else 5
    if ended.startswith("faulted: "):
        return "ub", None, None
    return "limit", None, None


def interp_row(ended: str, stdout: bytes) -> dict:
    kind, status, signal = ending(ended)
    row = {"seed": 0, "kind": kind, "stdout_sha256": hashlib.sha256(stdout).hexdigest(), "status": status, "signal": signal}
    return row | ({"message": ended[:200]} if kind != "normal" else {})


def _interp(libs, mir_root: Path, w: Path, crate_root: Path) -> list[dict]:
    m = build_mir.mir("cases", crate_root, mir_root, build_mir.LIBS)
    if m.returncode != 0:
        return [{"seed": 0, "kind": "limit", "message": ("mir: " + (m.stderr.strip().splitlines() or ["?"])[0])[:200]}]
    i = build_mir.interpret(libs, mir_root, w / "i.out")
    return [interp_row(i["ended"], i["stdout"])]


def run_gap(gen_name: str, seed: int, work: Path) -> dict:
    """C, I, X of one `gap:` program; returns a partial row (R comes later, per batch)."""
    t0 = _cpu()
    gen = importlib.import_module(f"twinrattle.gens.{gen_name}")
    w = work / f"{gen_name}-{seed}"
    w.mkdir(parents=True, exist_ok=True)
    src = gen.generate(seed)
    (w / "prog.rs").write_text(src)
    row = {"source": f"gap:{gen_name}", "origin": {"generator": f"twinrattle.gens.{gen_name}", "seed": seed}, "dir": str(w)}
    r = build_c.build(w / "prog.rs", w / "c", crate="cases")
    if r.returncode != 0:
        row["C"] = {"status": None, "built": False, "refusal": (r.stderr.strip().splitlines() or ["?"])[0][:200]}
        row["I"] = [{"seed": 0, "kind": "limit", "message": "not built by C"}]
    else:
        row["C"] = _out(execute.run_binary(w / "c", b""))
        row["I"] = _interp(build_mir.library(work), w / "prog.mir", w, w / "prog.rs")
    (w / "twin.rs").write_text(gen.twin(seed) if hasattr(gen, "twin") else make_twin(to_x(src)))
    x = subprocess.run(["rustc", "-O", "--edition", "2021", "--crate-name", "twin", "-o", str(w / "x"), str(w / "twin.rs")],
                       capture_output=True, text=True)
    row["X"] = _out(execute.run_binary(w / "x", b"")) if x.returncode == 0 else {"status": None, "built": False, "refusal": x.stderr.strip()[:200]}
    row["cpu_s"] = _cpu() - t0
    return row


def run_random(topic: str | None, seed: int, work: Path) -> dict:
    t0 = _cpu()
    w = work / f"random-{topic or 'whole'}-{seed}"
    pr = random_src.prune(random_src.generate(seed, topic), w)
    row = {"source": f"random-topic:{topic}" if topic else "random-whole", "origin": {"generator": "rattle //tests/random:random_program", "seed": seed}, "dir": str(w)}
    if pr.get("panicked"):
        row["origin"] |= {"panicked_cases": len(pr["panicked"]), "panic_agrees": pr["panic_agrees"], "cases": pr["cases"]}
    if not pr["ok"]:
        refused = {"status": None, "built": False, "refusal": pr.get("error", "")[-200:]}
        row |= {"C": {"status": None, "built": True}, "X": refused} if pr.get("side") == "X" else {"C": refused, "X": {"status": None, "built": False}}
    else:
        row["C"] = _out(execute.run_binary(w / "c", b""))
        row["X"] = _out(execute.run_binary(w / "x", b""))
    row["I"] = [{"seed": 0, "kind": "limit", "message": "two-crate program (support): I not wired"}]
    row["skipped_R"] = True
    row["cpu_s"] = _cpu() - t0
    return row


def run_official(path: str, work: Path) -> dict:
    """One of rattle's own test programs through C and I, and X if it is in the Rust dialect. No R: one program that
    stage0 can't build would fail its whole batch. A program that needs other crates or flags is refused by C here."""
    t0 = _cpu()
    src = sources.RATTLE / path
    w = work / ("official-" + path.replace("/", "_"))
    w.mkdir(parents=True, exist_ok=True)
    row = {"source": "official", "origin": {"path": path}, "dir": str(w), "skipped_R": True}
    r = build_c.build(src, w / "c", crate="cases")
    if r.returncode != 0:
        row["C"] = {"status": None, "built": False, "refusal": (r.stderr.strip().splitlines() or ["?"])[0][:200]}
        row["I"] = [{"seed": 0, "kind": "limit", "message": "not built by C"}]
    else:
        row["C"] = _out(execute.run_binary(w / "c", b""))
        row["I"] = _interp(build_mir.library(work.parent), w / "prog.mir", w, src)
        if path.endswith(".rs"):
            text = src.read_text()
            twin = src
            if "fn main() -> u8" in text:
                twin = w / "twin.rs"
                twin.write_text(make_twin(text))
            x = subprocess.run(["rustc", "-O", "-C", "overflow-checks=on", "--edition", "2024", "--crate-name", "twin", "-o", str(w / "x"), str(twin)],
                               capture_output=True, text=True)
            row["X"] = _out(execute.run_binary(w / "x", b"")) if x.returncode == 0 else {"status": None, "built": False, "refusal": x.stderr.strip()[:200]}
    row["cpu_s"] = _cpu() - t0
    return row


def _finish(row: dict, R: dict | None) -> dict:
    acc = lambda o: None if o is None else {**o, "accepted": bool(o.get("built"))}
    skipped = row.pop("skipped_R", False)
    cls, attr = classify.classify(acc(R) if R else None, acc(row["C"]), row["I"], acc(row.get("X")), skipped=skipped)
    out = {"case_id": f"TR-CASE-{ulid.new()}", "batch_id": row.pop("batch_id"), "source": row["source"], "origin": row["origin"],
           "C": row["C"], "I": row["I"], "class": cls, "run_ids": [RUN_ID]}
    if row.get("X"):
        out["X"] = row["X"]
    if R:
        out["R"] = R
    if attr:
        out["attribution"] = attr
    return out


def r_unsupported(o: dict | None) -> bool:
    """stage0's backend ends what it leaves out (unlisted float and vector operations, some overflows) with a silent
    SIGTRAP (rattle/bootstrap/BACKEND.md, "What it leaves out"): no reference verdict, not a divergence."""
    return bool(o) and o.get("signal") == 5


def r_batch(rows: list[dict], work: Path) -> float:
    """The reference R for a batch of C-accepted gap programs; fills row['R']. Returns R's CPU seconds."""
    t0 = _cpu()
    bw = work / f"rbatch-{ulid.new()}"
    progs = []
    for k, row in enumerate(rows):
        p = bw / "src" / f"p{k}.rt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("#![dialect(Rust)]\n" + (Path(row["dir"]) / "prog.rs").read_text())
        progs.append(p)
    batch.generate(progs, bw / "helpers", bw)
    res = build_r.build(bw, bw / "work", jobs=8, job_memory=4)
    if res["rc"] != 0 and not build_r.own_verdict(res["stderr"]):
        raise RuntimeError(f"stage0 failed in {bw}, for no reason in the programs: {res['stderr'][-400:]}")
    for k, row in enumerate(rows):
        if res["rc"] != 0:
            row["R"] = {"status": None, "built": False, "refusal": ("stage0: " + res["stderr"][-180:]).strip()}
            continue
        skipped = [l for l in res["skipped_cases"] if f"cases::case{k}::" in l]
        o = execute.run_binary(bw / "program_r", batch.selector(k), timeout=120)
        row["R"] = _out(o)
        if skipped:
            row["R"]["refusal"] = ("skipped: " + skipped[0])[:200]
            row["skipped_R"] = True
        elif r_unsupported(o):
            row["R"]["refusal"] = "stage0 backend: SIGTRAP on an operation it leaves out (BACKEND.md)"
            row["skipped_R"] = True
    subprocess.run(["rm", "-rf", str(bw / "work")])
    return _cpu() - t0


def _source(source: str, hours: float, plan: dict, work: Path, metrics: dict, metrics_path: Path, fh, pool, lock) -> None:
    """Runs one source to its budget. A batch's seeds are consumed only once its rows are written, so a kill repeats it."""
    with lock:
        m = metrics.setdefault(source, {"tried": 0, "both_accept": 0, "ub_tainted": 0, "divergences": 0, "cpu_h": 0.0, "classes": {},
                                        "next_seed": 0 if source == "official" else plan["seed"]})
    n = plan.get("batch", 255)
    while m["cpu_h"] < hours:
        seeds = range(m["next_seed"], m["next_seed"] + n)
        if source == "official":  # a finite list: the seed is the program's index
            seeds = sources.official()[seeds.start:seeds.stop]
            if not seeds:
                return
            futs = [pool.submit(run_official, p, work / "cases") for p in seeds]
        elif source.startswith("gap:"):
            futs = [pool.submit(run_gap, source[4:], s, work / "cases") for s in seeds]
        else:
            topic = source.split(":", 1)[1] if source.startswith("random-topic:") else None
            futs = [pool.submit(run_random, topic, s, work / "cases") for s in seeds]
        rows = [f.result() for f in futs]
        cpu = sum(r.pop("cpu_s") for r in rows)
        bid = f"TR-BATCH-{ulid.new()}"
        for r in rows:
            r["batch_id"] = bid
            if source in NO_REFERENCE:
                r["skipped_R"] = True
        ok = [r for r in rows if r["C"].get("built")]
        if ok and needs_reference(source):
            cpu += r_batch(ok, work)
        with lock:
            for r in rows:
                res = _finish(r, r.pop("R", None))
                fh.write(json.dumps(res, ensure_ascii=False) + "\n")
                m["tried"] += 1
                m["classes"][res["class"]] = m["classes"].get(res["class"], 0) + 1
                m["both_accept"] += int(res["C"].get("built", False) and res.get("X", {}).get("built", False))
                m["ub_tainted"] += int(res["class"] == "ub-tainted")
                m["divergences"] += int(res["class"].startswith("TR-D") and res["class"] != "TR-D4")
            fh.flush()
            m["next_seed"] += n
            m["cpu_h"] += cpu / 3600
            metrics_path.write_text(json.dumps(metrics, indent=1))
            print(source, json.dumps({k: v for k, v in m.items() if k != "classes"}), m["classes"], flush=True)
        for r in rows:  # the rows hold the outcomes; the per-case binaries and MIR would fill the disk
            subprocess.run(["rm", "-rf", r["dir"]]) if "dir" in r else None


def run(plan: dict, work: Path, out: Path, metrics_path: Path, pool) -> None:
    """Two lanes share the pool: sources that need R (one stage0 build at a time) and the others, which use the cores
    that R's serial phases leave idle. A lane's error is raised after the other lane has ended."""
    metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}
    lock = threading.Lock()
    with out.open("a") as fh, ThreadPoolExecutor(2) as lanes:
        def lane(with_r: bool) -> None:
            for source, hours in plan["sources"].items():
                if needs_reference(source) == with_r:
                    _source(source, hours, plan, work, metrics, metrics_path, fh, pool, lock)
        for f in [lanes.submit(lane, True), lanes.submit(lane, False)]:
            f.result()


def main(argv=None) -> int:
    a = argv or sys.argv[1:]
    plan = json.loads(Path(a[0]).read_text())
    work = Path(a[1])
    work.mkdir(parents=True, exist_ok=True)
    build_mir.library(work)
    with ProcessPoolExecutor(max_workers=plan.get("workers", 8)) as pool:
        run(plan, work, ROOT / "data" / plan.get("out", "campaigns.jsonl"), ROOT / "data" / plan.get("metrics", "campaigns.metrics.json"), pool)
    return 0


if __name__ == "__main__":
    sys.exit(main())
