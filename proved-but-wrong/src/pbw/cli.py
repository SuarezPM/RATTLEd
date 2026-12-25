"""`pbw` command line (Proved-but-Wrong)."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="pbw", description="Proved-but-Wrong: specification-fidelity defects in verified Rattle code")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ix = sub.add_parser("index", help="FunctionIndex + derived_audit (static)")
    ix.add_argument("--corpus", default="v1")
    ix.add_argument("--only")
    ix.add_argument("--no-set", action="store_true", help="do not write derived_audit into the lab manifest")
    li = sub.add_parser("lint", help="run detectors D01-D28 (static)")
    li.add_argument("--corpus", default="v1")
    li.add_argument("--only")
    li.add_argument("--out", default=str(DATA / "observations.v1.jsonl"))
    ca = sub.add_parser("calib", help="calibration set")
    ca.add_argument("what", choices=["build", "lint", "probe", "report", "verify", "try"])
    ca.add_argument("--host")
    ca.add_argument("--only", nargs="*")
    pe = sub.add_parser("probe", help="⊥-probe every function of corpus entries (sandboxed)")
    pe.add_argument("entries", nargs="+", help="corpus entry ids or name substrings")
    pe.add_argument("--corpus", default="v1")
    pe.add_argument("--out", default=str(DATA / "probe.v1.jsonl"))
    pe.add_argument("--inner", action="store_true", help="the libraries inside the entries that their top targets only depend on")
    sub.add_parser("baselines", help="PB-T026: SpecGuard, rattle-assure, rattle-audit on the calibration set (sandboxed)")
    mu = sub.add_parser("mutants", help="PB-T031: mutant sweep over corpus entries, tests as witnesses (sandboxed)")
    mu.add_argument("entries", nargs="+")
    mu.add_argument("--budget", type=int, default=300)
    mu.add_argument("--seed", type=int, default=20261219)
    mu.add_argument("--out", default=str(DATA / "mutants.v1.jsonl"))
    rp = sub.add_parser("report")
    rp.add_argument("what", choices=["lint", "mutation", "differential"])
    tr = sub.add_parser("triage", help="PB-T042: cases, labels and the raters' agreement")
    tr.add_argument("what", choices=["queue", "label", "report"])
    tr.add_argument("--rater")
    tr.add_argument("--blind", action="store_true", help="queue: only what a second rater should see, without the first's labels")
    df = sub.add_parser("defects", help="PB-T043: confirmed faults, each with a deduplicated Finding")
    df.add_argument("what", choices=["build"])
    a = ap.parse_args(argv)

    if a.cmd in ("triage", "defects"):
        import datetime
        from . import triage
        sweeps, file = sorted(DATA.glob("mutants.v1.?.jsonl")), DATA / "labels.v1.jsonl"
        if a.cmd == "defects":
            from rattle_lab.paths import DATA as LAB
            raters = ["agent-1", *(f"opencode-2.6.5/{m}/clean+rattle/v2.1" for m in ("deepseek-v4.1-flash", "muse-ember-1.1"))]
            r, rows = triage.round2(DATA / "labels.v2.jsonl", file, LAB / "findings", raters, DATA / "defects.v2.jsonl")
            (REPO / "results" / "triage-v2.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n")
            print(json.dumps({**r, "rows": rows}, indent=1, ensure_ascii=False))
            return 0
        if a.what == "report":
            r = triage.report(sweeps, file)
            (REPO / "results" / "triage.json").write_text(json.dumps(r, indent=1) + "\n")
            print(json.dumps(r))
            return 0
        done = triage.labels(file)
        for case, ms in triage.queue(sweeps).items():
            if a.rater and a.rater in done.get(case, {}):
                continue
            print(f"\n{case}" + ("" if a.blind else f"   {[(r, l['class']) for r, l in done.get(case, {}).items()]}"))
            for m in ms:
                print(f"  {m['op']} line {m['line']}: {m['original']!r} → {m['replacement']!r}")
            if a.what == "label":
                cls = input(f"class {triage.CLASSES}, or empty to stop: ").strip()
                if not cls:
                    break
                row = {"case": case, "class": cls, "rater": a.rater or ap.error("label needs --rater"), "at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "note": input("why: ")}
                if cls not in triage.CLASSES:
                    ap.error(f"no class {cls}")
                with file.open("a") as fh:
                    fh.write(json.dumps(row) + "\n")
        return 0

    if a.cmd == "index":
        from . import index
        idx, der, n = index.run(a.corpus, DATA, a.only, os.environ.get("LAB_RUN_ID"))
        print(f"indexed {n} entries -> {idx}")
        if not a.no_set:
            return subprocess.run(["lab", "corpus", "set-derived", "--version", a.corpus, "--file", str(der)]).returncode
        return 0
    if a.cmd == "lint":
        from .lint import detectors
        n = detectors.run_corpus(a.corpus, Path(a.out), a.only)
        print(f"lint observations: {n} -> {a.out}")
        return 0
    if a.cmd == "calib":
        from . import calib
        if a.what == "build":
            print(f"built {len(calib.build())} calibration cases")
            return 0
        if a.what == "probe":
            calib.run_probe(DATA / "calibration.probe.v1.json")
            return 0
        if a.what == "try":
            for r in calib.try_host(a.host, a.only):
                print(r["id"], "SHIPS" if r["ships"] else "refused", r.get("errors"), r.get("open"))
            return 0
        if a.what == "verify":
            calib.verify(DATA / ("calibration.ships.v1.json" if not a.only else "calibration.ships.partial.json"), a.only)
            return 0
        if a.what == "report":
            r = calib.report(DATA, REPO / "results" / "calibration.json")
            for t, v in r["tools"].items():
                print(t, {c: (x["hit"], x["n"]) for c, x in v["by_class"].items()}, "control FP", v["control_false_positives"])
            return 0
        res = calib.run_lint()
        (DATA / "calibration.lint.v1.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
        print(json.dumps(res["by_class"], indent=1))
        print("control detections:", res["control_detections"])
        miss = [c for c in res["cases"] if c["lint_hit"] is False]
        for m in miss:
            print("MISS", m["case_id"], "expected", m["expected"], "fired", m["fired"])
        return 0
    if a.cmd == "probe":
        from rattle_lab import corpus as labcorpus
        from rattle_lab.paths import DATA as LAB

        from . import probe
        ces = [e for e in labcorpus.load(a.corpus) if any(x == e["id"] or x in e["id"] for x in a.entries)]
        out = Path(a.out)
        rows = [json.loads(l) for l in out.read_text().splitlines()] if out.exists() else []
        done = set() if a.inner else {r["entry"] for r in rows}
        for ce in ces:
            if ce["id"] in done:
                continue
            obs = probe.probe_entry(ce, LAB / "scratch" / "pb-probe" / ce["name"], inner={r["target"] for r in rows if r["entry"] == ce["id"]} if a.inner else None)
            with out.open("a") as fh:
                for o in obs:
                    fh.write(json.dumps(o, ensure_ascii=False) + "\n")
            print(ce["id"], {s: sum(o["status"] == s for o in obs) for s in {o["status"] for o in obs}}, flush=True)
        return 0
    if a.cmd == "baselines":
        from . import baselines
        res = baselines.run(DATA / "baselines.v1.json")
        for name, r in res.items():
            det = [c for c in r["cases"] if c["detected"]]
            print(name, r["status"], r.get("reason", ""), f"detected {sum(c['class'] != 'control' for c in det)} cases,",
                  f"{sum(c['class'] == 'control' for c in det)} controls flagged")
        return 0
    if a.cmd == "mutants":
        from collections import Counter

        from rattle_lab import corpus as labcorpus
        from rattle_lab.paths import DATA as LAB

        from . import mutloop
        out = Path(a.out)
        done = {json.loads(l)["entry"] for l in out.read_text().splitlines()} if out.exists() else set()
        for ce in [e for e in labcorpus.load("v1") if any(x == e["id"] or x in e["id"] for x in a.entries)]:
            if ce["id"] in done:
                continue
            try:
                res = mutloop.run_entry(ce, LAB / "scratch" / "pb-mutants" / ce["name"], a.budget, a.seed)
            except Exception as e:  # recorded, not fatal
                res = [{"entry": ce["id"], "error": repr(e)[:300], "rows": []}]
            with out.open("a") as fh:
                for r in res:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(ce["id"], Counter((x["status"], x.get("tests")) for r in res for x in r.get("rows", [])), flush=True)
        return 0
    if a.cmd == "report":
        from . import report
        if a.what == "mutation":
            r = report.mutation([DATA / f"mutants.v1.{k}.jsonl" for k in "abcdef" if (DATA / f"mutants.v1.{k}.jsonl").exists()], REPO / "results" / "mutation.json", DATA / "mutants.not-judged.jsonl", DATA / "mutants.in-proofs.jsonl")
            print(json.dumps({k: v for k, v in r.items() if k != "per_entry"}))
            return 0
        if a.what == "differential":
            r = report.differential(DATA / "diff", REPO / "results" / "differential.json", REPO / "figures" / "differential.tex")
            print(json.dumps({k: v for k, v in r.items() if k != "rows"}))
            return 0
        print(report.lint(DATA / "observations.v1.jsonl", REPO / "figures"))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
