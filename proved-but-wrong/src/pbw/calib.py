"""Calibration (PB-T024/T025): apply planted-defect patches to host copies and score each technique."""
import json
import math
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

from . import buildfile
from .lint import detectors

REPO = Path(__file__).resolve().parents[2]
CAL = REPO / "calibration"
BUILD = CAL / "build"


def key() -> list[dict]:
    k = json.loads((CAL / "answer-key.json").read_text())
    for c in k:
        assert {"case_id", "host", "class", "patch_path", "expected"} <= set(c), c
        assert c["class"] in ("K1", "K2", "K3", "K4", "K5", "control")
        assert c["expected"]["probe"] in ("certified", "open", "baseline-refused", "n/a")  # n/a: proved = False, no `.dev`
    return k


def build() -> list[Path]:
    out = []
    if BUILD.exists():
        shutil.rmtree(BUILD)
    for c in key():
        dst = BUILD / c["case_id"]
        shutil.copytree(CAL / "hosts" / c["host"], dst)
        if c["patch_path"]:
            r = subprocess.run(["patch", "-p1", "-s", "--no-backup-if-mismatch", "-i", str(CAL / c["patch_path"])], cwd=dst, capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(f"{c['case_id']}: {r.stdout}{r.stderr}")
        out.append(dst)
    return out


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def run_lint() -> dict:
    """Static part of PB-T025: lint recall per class (expected detectors fired) and false positives on controls."""
    res = {"cases": [], "by_class": {}}
    hits = defaultdict(lambda: [0, 0])
    fp_controls = []
    for c in key():
        root = BUILD / c["case_id"]
        crate = detectors.load_crate(root)
        readme = (root / "README.md").read_text() if (root / "README.md").exists() else ""
        got = {o["result"]["detector"] for o in detectors.lint_crate(crate, f"cal:{c['case_id']}", readme, buildfile.parse_tree(root))}
        base = set()
        if c["class"] != "control":
            hb = BUILD / f"CTRL-{c['host']}"
            hc = detectors.load_crate(hb)
            hr = (hb / "README.md").read_text() if (hb / "README.md").exists() else ""
            base = {o["result"]["detector"] for o in detectors.lint_crate(hc, "cal:ctrl", hr, buildfile.parse_tree(hb))}
        exp = set(c["expected"]["detectors"])
        new = got - base if c["class"] != "control" else got
        ok = exp <= got if exp else None
        res["cases"].append({"case_id": c["case_id"], "class": c["class"], "expected": sorted(exp), "fired": sorted(got), "new_vs_control": sorted(new), "lint_hit": ok})
        if exp:
            hits[c["class"]][0] += bool(ok)
            hits[c["class"]][1] += 1
        if c["class"] == "control" and got:
            fp_controls.append({"case_id": c["case_id"], "fired": sorted(got)})
    for cls, (k, n) in sorted(hits.items()):
        p, lo, hi = wilson(k, n)
        res["by_class"][cls] = {"hit": k, "n": n, "recall": round(p, 3), "ci95": [round(lo, 3), round(hi, 3)]}
    res["control_detections"] = fp_controls
    return res


PROBE_TARGETS = {  # host -> (crate/target name, function probed)
    "separate_a": ("a", "max"), "allowing_frugal": ("frugal", "half"), "set_tree": ("tree", "contains"),
    "orders_sorted": ("sorted", "gap"), "quadratic_roots": ("roots", "root"), "cat": ("cat", "write_all"),
    "calhost": ("calhost", "larger"),  # controls probe `larger`
}
PROBE_CASES = {"K1-01": "max", "K1-02": "half", "K1-03": "contains", "K1-04": "bump", "K1-05": "half", "K1-06": "distance",
               "K1-07": "count", "K1-08": "gap", "K1-09": "root"}


def run_probe(out: Path) -> list[dict]:
    """Probe calibration: K1 cases expected `certified`, controls expected `open` (PB-SC-002 probe part)."""
    from rattle_lab.paths import DATA

    from . import probe
    res = []
    for c in key():
        if c["case_id"] not in PROBE_CASES and c["class"] != "control":
            continue
        target, fn = PROBE_TARGETS[c["host"]]
        fn = PROBE_CASES.get(c["case_id"], fn)
        try:
            r = probe.run_one(BUILD / c["case_id"], fn, target, target, DATA / "scratch" / "pb-calib" / c["case_id"], task="PB-T025")
        except Exception as e:  # a case that breaks the harness is recorded, not fatal
            r = {"status": "error", "errors": [repr(e)[:200]]}
        if r.get("status") == "certified-candidate":
            r["confirm"] = probe.confirm(r["mod"], target, task="PB-T025")
            r["status"] = "certified" if r["confirm"]["certified"] else "closed-but-build-fails"
        import shutil, subprocess
        ob = DATA / "scratch" / "pb-calib" / c["case_id"]
        for d in list(ob.glob(".bazel")) + list(ob.glob("ob.*")) + list(ob.glob("disk-cache")):
            subprocess.run(["chmod", "-R", "u+w", str(d)])
            shutil.rmtree(d, ignore_errors=True)
        row = {"case_id": c["case_id"], "class": c["class"], "fn": fn, "expected": c["expected"]["probe"],
               "got": r.get("status"), "detail": {k: v for k, v in r.items() if k not in ("mod",)}}
        res.append(row)
        out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
        print(row["case_id"], row["expected"], row["got"], flush=True)
    return res


def report(data: Path, out: Path) -> dict:
    """results/calibration.json (PB-SC-002, RQ7): recall per class with Wilson 95 % intervals for lint, the probe and
    each baseline, plus false positives on the controls. Recall counts only cases that ship; the cases refused by
    design (Rattle guards the form) are listed apart. Mutant and claim columns join with PB-T029/T038."""
    def ci(k, n):
        p, lo, hi = wilson(k, n)
        return {"hit": k, "n": n, "recall": None if n == 0 else round(p, 3), "ci95": None if n == 0 else [round(lo, 3), round(hi, 3)]}
    res = {"cases": len(key()), "tools": {}}
    lint = json.loads((data / "calibration.lint.v1.json").read_text())
    # Same denominator as the baselines: every case of the class; detected = some detector fires that the unmodified
    # host does not (`new_vs_control`). `by_expected` keeps the earlier view (only cases with an expected detector).
    ships = {c["case_id"]: c.get("ships", True) for c in key()}
    res["refused_by_design"] = sorted(k for k, v in ships.items() if not v)
    by_all = {}
    for cls in sorted({c["class"] for c in lint["cases"]} - {"control"}):
        cs = [c for c in lint["cases"] if c["class"] == cls and ships.get(c["case_id"], True)]
        by_all[cls] = ci(sum(bool(c["new_vs_control"]) for c in cs), len(cs))
    res["tools"]["pbw-lint"] = {"by_class": by_all, "by_expected": lint["by_class"], "control_false_positives": len(lint["control_detections"])}
    probe = json.loads((data / "calibration.probe.v1.json").read_text())
    k1 = [r for r in probe if r["class"] == "K1"]
    ctl = [r for r in probe if r["class"] == "control"]
    res["tools"]["pbw-probe"] = {"by_class": {"K1": ci(sum(r["got"] == r["expected"] for r in k1), len(k1))},
                                 "control_false_positives": sum(r["got"] == "certified" for r in ctl), "controls": len(ctl)}
    base = data / "baselines.v1.json"
    if base.exists():
        for name, t in json.loads(base.read_text()).items():
            by = {}
            for cls in sorted({c["class"] for c in t["cases"]} - {"control"}):
                cs = [c for c in t["cases"] if c["class"] == cls and ships.get(c["case_id"], True)]
                by[cls] = ci(sum(c["detected"] for c in cs), len(cs))
            res["tools"][name] = {"status": t["status"], "by_class": by,
                                  "control_false_positives": sum(c["detected"] for c in t["cases"] if c["class"] == "control")}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    return res


def verify(out: Path, only: list[str] | None = None) -> list[dict]:
    """Does each calibration case ship? One warm sandboxed session per host applies each case's patch, checks it
    (`.dev`, or `bazel build` for check=build cases such as proved = False) and restores the files."""
    from rattle_lab.paths import DATA

    from . import sandbox_copy as sc
    rows = []
    by_host = defaultdict(list)
    for c in key():
        if not only or c["case_id"] in only:
            by_host[c["host"]].append(c)
    for host, cs in sorted(by_host.items()):
        target, _ = PROBE_TARGETS[host]
        work = DATA / "scratch" / "pb-calib-verify" / host
        mod = sc.make(CAL / "hosts" / host, work, target)
        vs = [{"id": c["case_id"], "edits": patch_edits(CAL / c["patch_path"], mod) if c["patch_path"] else [],
               "check": c.get("check", "dev")} for c in cs]
        res = sc.session({"mode": "variants", "work": str(work), "cwd": str(mod), "label": f"//:{target}", "crate": target,
                          "crate_dir": str(mod), "root": str(mod), "variants": vs, "timeout": 1200}, project="PB", task="PB-T024")
        exp = {c["case_id"]: c.get("ships", True) for c in cs}
        for r in res["rows"]:
            r.update(host=host, expected_ships=exp[r["id"]], as_designed=r["ships"] == exp[r["id"]])
            rows.append(r)
            print(r["id"], host, "ships" if r["ships"] else "refused", "" if r["as_designed"] else "UNEXPECTED " + str(r["errors"][:1]), flush=True)
        out.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    return rows


def patch_edits(patch: Path, mod: Path) -> list:
    """A patch as whole-file edits [(rel, old text, new text)] against the host copy `mod` (applied with `patch`)."""
    import tempfile
    files = [l[6:].split("\t")[0] for l in patch.read_text().splitlines() if l.startswith("+++ b/")]
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(mod, Path(t) / "m", ignore=shutil.ignore_patterns(".bazel", "bazel-*"))
        r = subprocess.run(["patch", "-p1", "-s", "--no-backup-if-mismatch", "-i", str(patch)], cwd=Path(t) / "m", capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"{patch.name}: {r.stdout}{r.stderr}")
        return [(f, (mod / f).read_text(), (Path(t) / "m" / f).read_text()) for f in files]

def try_host(host: str, ids: list[str] | None = None) -> list[dict]:
    """Run calibration/cases.py's cases of one host (and the unmodified host) in one warm sandboxed session."""
    import importlib.util

    from rattle_lab.paths import DATA

    from . import sandbox_copy as sc
    spec = importlib.util.spec_from_file_location("cases", CAL / "cases.py")
    mod_cases = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod_cases)
    target, _ = PROBE_TARGETS[host]
    work = DATA / "scratch" / "pb-calib-try" / host
    mod = sc.make(CAL / "hosts" / host, work, target)
    vs = [{"id": "CTRL", "edits": []}] + [{"id": c["case_id"], "edits": c["edits"], "check": c.get("check", "dev")} for c in mod_cases.CASES.values()
                                          if c["host"] == host and (not ids or c["case_id"] in ids)]
    res = sc.session({"mode": "variants", "work": str(work), "cwd": str(mod), "label": f"//:{target}", "crate": target,
                      "crate_dir": str(mod), "root": str(mod), "variants": vs, "timeout": 1200}, project="PB", task="PB-T024")
    return res["rows"]
