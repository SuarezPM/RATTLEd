"""TR-FR-003 asks for three seeds of the interpreter, and the campaign used one (0). This runs seeds 1 and 2 on its `gap:` programs.
Usage: more_seeds.py WORK OUT.jsonl PER_SOURCE. PER_SOURCE programs of each, evenly spaced, or all if there are fewer."""
import importlib
import json
import shutil
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from twinrattle import build_mir, campaign

DATA = Path(__file__).resolve().parents[1] / "data" / "campaigns.jsonl"


def one(a) -> dict:
    source, seed, want, work = a
    w = work / f"{source[4:]}-{seed}"
    w.mkdir(parents=True, exist_ok=True)
    (w / "prog.rs").write_text(importlib.import_module(f"twinrattle.gens.{source[4:]}").generate(seed))
    m = build_mir.mir("cases", w / "prog.rs", w / "prog.mir", build_mir.LIBS)
    row = {"source": source, "seed": seed, "I": []}
    for s in (1, 2):
        i = build_mir.interpret(build_mir.library(work), w / "prog.mir", w / f"i{s}.out", seed=s) if m.returncode == 0 else {"ended": "mir", "stdout": b""}
        got = campaign.interp_row(i["ended"], i["stdout"]) | {"seed": s}
        row["I"].append(got | {"same": all(got.get(k) == want.get(k) for k in ("kind", "status", "signal", "stdout_sha256"))})
    shutil.rmtree(w)
    return row


if __name__ == "__main__":
    work, out, n = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
    by = defaultdict(list)
    for r in map(json.loads, DATA.open()):
        if r["source"].startswith("gap:"):
            by[r["source"]].append((r["source"], r["origin"]["seed"], r["I"][0]))
    todo = [(*rs[k * len(rs) // m], work) for rs in by.values() for m in [min(n, len(rs))] for k in range(m)]
    build_mir.library(work)
    seen = Counter()
    with ProcessPoolExecutor(4) as pool, out.open("w") as f:
        for r in pool.map(one, todo, chunksize=16):
            f.write(json.dumps(r) + "\n")
            for i in r["I"]:
                seen[r["source"], i["kind"], i["same"]] += 1
    for k, v in sorted(seen.items()):
        print(*k, v)
