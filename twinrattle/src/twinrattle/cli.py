"""`twinrattle` command line."""
import argparse
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="twinrattle", description="Differential testing and translation validation of Rattle's front end")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("classify", help="classify stored outcomes (TR-R3)")
    k = sub.add_parser("kfb", help="known-fault benchmark")
    k.add_argument("what", choices=["scaffold", "run", "report"])
    k.add_argument("--only")
    cm = sub.add_parser("cost-point", help="TR-T011: one stage0 build of the first N reference programs, fresh WORK")
    cm.add_argument("--n", type=int, required=True)
    cm.add_argument("--jobs", type=int, required=True)
    cm.add_argument("--job-memory", type=int, required=True)
    r3 = sub.add_parser("r3", help="TR-T009: a 3-case reference batch through stage0 (oracle R)")
    r3.add_argument("--jobs", type=int, default=4)
    r3.add_argument("--job-memory", type=int, default=6)
    rf = sub.add_parser("reference", help="TR-T012: the reference suite through C and I")
    rf.add_argument("--no-interpret", action="store_true")
    rf.add_argument("--r", action="store_true", help="oracle R (stage0, heavy) instead of C and I")
    rd = sub.add_parser("random", help="TR-T021: a random-whole / random-topic program, pruned, through C and X")
    rd.add_argument("--seed", type=int, required=True)
    rd.add_argument("--topic", default=None)
    rd.add_argument("--work", required=True)
    rp = sub.add_parser("report", help="tables generated from data")
    rp.add_argument("what", choices=["agreement", "kfb", "coverage"])
    rp.add_argument("--suite", default="reference-tests")
    rp.add_argument("--metric-file")
    a = ap.parse_args(argv)
    if a.cmd == "random":
        import json
        from pathlib import Path

        from . import execute, random_src
        w = Path(a.work)
        r = random_src.prune(random_src.generate(a.seed, a.topic), w)
        row = {"source": "random-topic" if a.topic else "random-whole", "seed": a.seed, "topic": a.topic,
               **{k: v for k, v in r.items() if k != "base"}}
        if r["ok"]:
            (w / "base.txt").write_text("\n".join(r["base"]) + "\n")
            for side in ("C", "X"):
                o = execute.run_binary(w / side.lower(), b"")
                row[side] = {k: o.get(k) for k in ("status", "signal", "stdout_sha256")}
            row["same_trace"] = row["C"] == row["X"]
        print(json.dumps(row))
        return 0 if r["ok"] else 1
    if a.cmd == "report":
        from . import report
        if a.what == "coverage":
            from pathlib import Path
            print(report.coverage(Path(a.metric_file) if a.metric_file else None))
            return 0
        print(report.kfb() if a.what == "kfb" else report.agreement(a.suite))
        return 0
    if a.cmd == "cost-point":
        import json
        import shutil
        import time

        from rattle_lab.paths import DATA

        from . import batch, build_r, reference
        out = DATA / "scratch" / f"tr-cost-n{a.n}-j{a.jobs}-m{a.job_memory}"
        shutil.rmtree(out, ignore_errors=True)
        progs = reference.programs()[:a.n]
        batch.generate(progs, reference.H / "helpers", out)
        t = time.monotonic()
        res = build_r.build(out, out / "work", a.jobs, a.job_memory)
        work_bytes = sum(f.stat().st_size for f in (out / "work").rglob("*") if f.is_file())
        print(json.dumps({"n": a.n, "jobs": a.jobs, "job_memory": a.job_memory, "rc": res["rc"],
                          "wall_s": round(time.monotonic() - t, 1), "work_bytes": work_bytes}))
        shutil.rmtree(out / "work", ignore_errors=True)
        return res["rc"]
    if a.cmd == "r3":
        import json
        import time

        from rattle_lab.paths import DATA

        from . import batch, build_r, execute, reference
        out = DATA / "scratch" / "tr-r3"
        progs = [p for p in reference.programs() if "declared" not in p.read_text()][:3]
        batch.generate(progs, reference.H / "helpers", out)
        t = time.monotonic()
        res = build_r.build(out, out / "work", a.jobs, a.job_memory)
        res["wall_s"] = round(time.monotonic() - t, 1)
        rows = []
        if res["rc"] == 0:
            for i, p in enumerate(progs):
                o = execute.run_binary(out / "program_r", batch.selector(i))
                got = f"{o['stdout_excerpt']} returns {o['status']}"
                rows.append({"case": str(p.relative_to(reference.H / "programs")), "got": got, "match": reference.same(got, reference.expected(p))})
        res["cases"] = rows
        print(json.dumps(res, indent=1))
        return 0 if res["rc"] == 0 and all(r["match"] for r in rows) else 1
    if a.cmd == "reference":
        from pathlib import Path

        from rattle_lab.paths import DATA

        from . import reference
        repo = Path(__file__).resolve().parents[2]
        if a.r:
            rows = reference.run_r(DATA / "scratch" / "tr-reference-r", repo / "data" / "reference.r.v1.jsonl")
            print(f"R: {sum(1 for r in rows if r['R'].get('match'))}/{len(rows)} match //=")
            return 0
        res = reference.run(DATA / "scratch" / "tr-reference", repo / "data" / "reference.v1.jsonl", not a.no_interpret)
        for o in ("C", "I"):
            m = sum(1 for r in res if r.get(o, {}).get("match"))
            ref = sum(1 for r in res if "refused" in r.get(o, {}))
            print(f"{o}: {m}/{len(res)} match //=, {ref} refused")
        return 0
    if a.cmd == "kfb" and a.what == "run":
        from collections import Counter

        from . import kfb
        res = kfb.run(only=a.only)
        for m in res:
            if m.get("outcomes"):
                print(m["kfb_id"], m["status"], m["detected_by"], m["outcomes"])
        print(dict(Counter(m["status"] for m in res)))
        return 0
    if a.cmd == "kfb" and a.what == "scaffold":
        from . import kfb
        n = kfb.scaffold()
        print(f"scaffolded {n} KFB items")
        return 0
    print(f"{a.cmd}: not implemented yet", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
