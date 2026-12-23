"""Confirm a PB candidate (PB-T031 triage): N fresh verdict builds of one mutant, plus one session that checks a
strengthened contract against the published body. Usage: confirm_candidate.py SPEC.json  (see the spec keys below)."""
import json
import subprocess
import sys
from pathlib import Path

from rattle_lab.paths import ROOT

from pbw import probe, sandbox_copy as sc

spec = json.loads(Path(sys.argv[1]).read_text())
ce = next(json.loads(l) for l in open(ROOT / "workspaces/lab/corpus/manifest.v1.jsonl")
          if json.loads(l)["id"] == spec["entry"])
base = ROOT / "workspaces/lab/scratch/pb-finding"
out = {"entry": spec["entry"], "confirm": [], "strong": None}


def edit(root: Path, rel: str, old: str, new: str):
    f = root / rel
    s = f.read_text()
    assert s.count(old) == 1, (rel, old)
    f.write_text(s.replace(old, new))


for k in range(spec.get("confirmations", 2)):
    work = base / f"{spec['name']}-{k + 1}"
    subprocess.run(["rm", "-rf", str(work)], check=True)
    work.mkdir(parents=True)
    wrap, root = sc.make_entry(ce, work)
    subprocess.run(["chmod", "-R", "u+w", str(root)], check=True)
    edit(root, *spec["mutant"])
    r = probe.confirm(wrap, spec["target"], task="PB-T031", label=spec["label"], rules_dir=root)
    out["confirm"].append(r)
    print("confirm", k + 1, r, flush=True)

work = base / f"{spec['name']}-strong"
subprocess.run(["rm", "-rf", str(work)], check=True)
work.mkdir(parents=True)
wrap, root = sc.make_entry(ce, work)
subprocess.run(["chmod", "-R", "u+w", str(root)], check=True)
job = {"mode": "variants", "work": str(work), "cwd": str(wrap), "label": spec["label"], "crate": spec["target"],
       "crate_dir": str(root), "root": str(root), "entry": spec["entry"], "timeout": 3600,
       "variants": [{"id": "strong", "edits": [spec["strong"]]}]}
out["strong"] = sc.session(job, project="PB", task="PB-T031", timeout=4 * 3600)
print("strong", json.dumps(out["strong"])[:2000], flush=True)
Path(spec["result"]).write_text(json.dumps(out, indent=1))
