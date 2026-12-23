"""PB-T029: the mutant proof loop over one crate, in one warm sandboxed session (pbw.session `mutants` mode).
Survivors are confirmed with a fresh build (probe.confirm) of the crate carrying that mutant."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from . import mutate, probe, rtscan, sandbox_copy as sc
from .session import test_modules


def plan(crate_dir: Path, root: Path, budget: int, seed: int, only: str | None = None) -> list[dict]:
    tests = test_modules(crate_dir)
    muts = []
    base, files = probe.sources(crate_dir)
    for f in files:
        text = f.read_text()
        items = {it.item_path: it for it in rtscan.scan_text(text, str(f.relative_to(root)))}
        for m in mutate.candidates(text, str(f.relative_to(root))):
            it = items.get(m.item_path)
            if it is None or not probe.eligible(it)[0] or "#[test]" in it.attrs:
                continue
            if set(f.relative_to(base).with_suffix("").parts) & tests:
                continue
            goal = probe.goal_name(crate_dir, f, it)
            if only and goal != only:
                continue
            muts.append((m, f, goal))
    chosen = {id(m) for m in mutate.select([m for m, _, _ in muts], budget, seed)}
    return [{**asdict(m), "file": str(f), "goal": goal} for m, f, goal in muts if id(m) in chosen]


def run(mod: Path, label: str, crate_dir: Path, root: Path, crate: str, work: Path, budget: int = 300,
        seed: int = 20261219, only: str | None = None, task: str = "PB-T029", confirm: bool = True,
        witness: str | None = None, entry: str | None = None) -> dict:
    ms = plan(crate_dir, root, budget, seed, only)
    res = sc.session({"mode": "mutants", "work": str(work), "cwd": str(mod), "label": label, "crate": crate, "entry": entry,
                      "crate_dir": str(crate_dir), "root": str(root), "mutants": ms, "timeout": 1200, "witness": witness},
                     project="PB", task=task)
    by = {m["mutant_id"]: m for m in ms}
    for r in res["rows"]:
        m = by[r["mutant_id"]]
        r.update(op=m["op"], goal=m["goal"], line=m["line"], original=m["original"], replacement=m["replacement"])
        if r["status"] == "survived" and confirm:
            f = Path(m["file"])
            orig = f.read_text()
            f.write_text(orig[:m["start"]] + m["replacement"] + orig[m["end"]:])
            try:
                c = probe.confirm(mod, label.split(":")[-1], task=task, label=label if label.startswith("@") else None,
                                  rules_dir=crate_dir)
            finally:
                f.write_text(orig)
            r["confirm"] = c
            r["status"] = "survived-confirmed" if c["certified"] else "survived-unconfirmed"
    return res


def run_host_case(case_dir: Path, target: str, work: Path, budget: int = 50, seed: int = 20261219, only: str | None = None,
                  task: str = "PB-T030", confirm: bool = False) -> dict:
    """Mutants on a calibration case, with the host's own tests as witness."""
    m = sc.make(Path(case_dir), Path(work), target)
    b = m / "BUILD.bazel"
    b.write_text(b.read_text().replace('load("@rattle//bazel:rules.bzl", "rattle_library")',
                                       'load("@rattle//bazel:rules.bzl", "rattle_library", "rattle_test")')
                 + f'\nrattle_test(name = "pbw_witness", crate = ":{target}", proved = False)\n')
    return run(m, f"//:{target}", m, m, target, Path(work), budget, seed, only, task, confirm, witness="//:pbw_witness")


def run_entry(ce: dict, work: Path, budget: int = 300, seed: int = 20261219, task: str = "PB-T031", confirm: bool = False) -> list[dict]:
    """PB-T031: mutants over every crate of a corpus entry, with the crate's own tests as witness (PB-T030)."""
    import re
    import subprocess

    wrap, root = sc.make_entry(ce, Path(work))
    subprocess.run(["chmod", "-R", "u+w", str(root.parent)], check=True)
    b = wrap / "BUILD.bazel"
    actuals = re.findall(r'actual = "([^"]+)"', b.read_text())
    tests = "".join(f'\nrattle_test(name = "pbw_witness_{k}", crate = "{a}", proved = False)\n' for k, a in enumerate(actuals))
    b.write_text('load("@rattle//bazel:rules.bzl", "rattle_test")\n' + b.read_text() + tests)
    out = []
    for k, actual in enumerate(actuals):
        pkg, target = actual.split("//", 1)[1].split(":")
        res = run(wrap, actual, root / pkg, root, target, Path(work), budget, seed, task=task, confirm=confirm,
                  witness=f"//:pbw_witness_{k}", entry=ce["id"])
        out.append({"entry": ce["id"], "target": actual, **res})
    return out
