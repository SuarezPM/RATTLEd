"""TR-T031: is a TR-D6 row (C and X differ) rustc's optimizer? Rebuilds both programs of a random-topic seed, and X again at opt-level 0.
Usage: d6_triage.py TOPIC SEED OUT. Says how the outputs differ, and whether rustc without optimization prints what Rattle prints."""
import difflib
import subprocess
import sys
from pathlib import Path

from rattle_lab import sandbox
from twinrattle import random_src

topic, seed, w = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3]).resolve() / sys.argv[2]
w.mkdir(parents=True, exist_ok=True)
if not random_src.prune(random_src.generate(seed, topic), w)["ok"]:
    sys.exit("not built")
subprocess.run(["rustc", "-C", "opt-level=0", "-C", "overflow-checks=on", "--edition", "2024", "--crate-name", "twin", "--extern", f"support={w}/libsupport.rlib", "-o", str(w / "x0"), str(w / "twin.rs")], check=True, capture_output=True)
out = {}
for b in ("c", "x", "x0"):
    scratch = w / f"scratch-{b}"
    scratch.mkdir(exist_ok=True)
    r = subprocess.run(sandbox.build([str(w / b)], scratch, mem_gib=4, ro=[w]), capture_output=True, timeout=120)
    out[b] = (r.returncode, r.stdout)
    (w / f"{b}.out").write_bytes(r.stdout)
lines = lambda b: out[b][1].decode(errors="replace").splitlines()
print(topic, seed, "C = X:", out["c"] == out["x"], "| C = X at O0:", out["c"] == out["x0"])
print("\n".join([x for x in difflib.unified_diff(lines("c"), lines("x"), "Rattle", "rustc -O", lineterm="", n=0)][:12]))
