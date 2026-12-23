"""FunctionIndex + derived_audit per corpus entry (PB-FR-001/003). Static only: no toolchain, no execution."""
import json
import re
from dataclasses import asdict
from pathlib import Path

from rattle_lab import corpus as labcorpus

from . import buildfile, rtscan
from .lint.detectors import VENDORED


def eligible(ce: dict) -> bool:
    """PB population: every pinned entry except forks of the compiler itself (decision D-PB-01)."""
    return ce["build_status"] != "upstream-gone" and (ce.get("index_audit") or {}).get("kind") != "fork"

HOLE = re.compile(r"(?<![\w?])\?[A-Za-z_][\w-]*")
INVARIANT_KEY = re.compile(r"(?m)^\s*loop-[\w-]+\s*=")
FOREIGN = re.compile(r'extern\s+"C"|#\[link|\bforeign\b|ffi::')


def entry_root(ce: dict) -> Path:
    return labcorpus.checkout(ce)


def index_entry(ce: dict) -> tuple[dict, dict]:
    root = entry_root(ce)
    fns = []
    rt_files = sorted(p for p in root.rglob("*.rt") if p.is_file() and not VENDORED.search(str(p.relative_to(root))))
    for f in rt_files:
        try:
            for it in rtscan.scan_file(f, root):
                d = asdict(it)
                fns.append(d)
        except Exception as e:  # a scanner crash on community text is data, not a failure
            fns.append({"file": str(f.relative_to(root)), "error": repr(e)[:200]})
    antt = sorted(p for p in root.rglob("*.antt") if p.is_file() and not VENDORED.search(str(p.relative_to(root))))
    rs = sorted(p for p in root.rglob("*.rs") if p.is_file() and not VENDORED.search(str(p.relative_to(root))))
    rules = buildfile.parse_tree(root)
    proved_false, unproved, axioms = [], [], []
    for pkg, rs_ in rules.items():
        for r in rs_:
            label = f"{pkg}:{r.name}"
            if r.attrs.get("proved") == "False":
                proved_false.append(label)
            u = r.attrs.get("unproved")
            if isinstance(u, list):
                unproved += [f"{label}:{x}" for x in u]
            elif u not in (None, "[]"):
                unproved.append(f"{label}:{u}")
            ax = r.attrs.get("axioms")
            if isinstance(ax, list):
                axioms += [f"{label}:{x}" for x in ax]
            elif ax not in (None, "[]"):
                axioms.append(f"{label}:{ax}")
    clauses = [c for f in fns for c in f.get("clauses", [])]
    holes = 0
    inv = 0
    for a in antt:
        t = a.read_text(errors="replace")
        t = re.sub(r"--[^\n]*", "", t)
        holes += len(HOLE.findall(t))
        inv += len(INVARIANT_KEY.findall(t))
    foreign = sum(len(FOREIGN.findall(f.read_text(errors="replace"))) for f in rt_files)
    derived = {
        "rt_files": len(rt_files), "rs_files": len(rs), "antt_files": len(antt),
        "contract_clauses": len(clauses),
        "requires": sum(c["kind"] == "requires" for c in clauses),
        "ensures": sum(c["kind"] == "ensures" for c in clauses),
        "invariant_entries": inv,
        "total_marks": sum("total" in f.get("marks", []) for f in fns),
        "never_panics_marks": sum("never_panics" in f.get("marks", []) for f in fns),
        "proved_false_targets": sorted(proved_false), "unproved_modules": sorted(unproved), "axioms": sorted(axioms),
        "foreign_imports": foreign, "holes": holes,
    }
    findex = {"id": ce["id"], "functions": fns, "rules": {k: [{"kind": r.kind, "line": r.line, **r.attrs} for r in v] for k, v in rules.items()}}
    return findex, derived


def run(version: str, out_dir: Path, only: str | None = None, run_id: str | None = None) -> tuple[Path, Path, int]:
    rows = labcorpus.load(version)
    out_dir.mkdir(parents=True, exist_ok=True)
    idx_path = out_dir / f"index.{version}.jsonl"
    der_path = out_dir / f"derived.{version}.jsonl"
    n = 0
    with open(idx_path, "w") as fi, open(der_path, "w") as fd:
        for ce in rows:
            if not eligible(ce) or (only and only not in ce["id"]):
                continue
            try:
                findex, derived = index_entry(ce)
            except Exception as e:
                print(f"[index] {ce['id']}: {e}")
                continue
            if derived["rt_files"] == 0:
                continue
            if run_id:
                derived["derived_by_run"] = run_id
            for f in findex["functions"]:
                for cl in f.get("clauses", []):
                    cl["text"] = cl["text"][:400]  # keep the index small; full text stays in the checkout
            fi.write(json.dumps(findex, ensure_ascii=False) + "\n")
            fd.write(json.dumps({"id": ce["id"], "derived_audit": derived}) + "\n")
            n += 1
    return idx_path, der_path, n
