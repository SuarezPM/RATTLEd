"""Generated programs through another compiler of Rattle, against rustc: `python -m twinrattle.forks OUT.jsonl SEED N [SOURCE…]`.

TWIN_RATTLE names the compiler and TWIN_LIBRARY its built library (build_c.py). It runs inside one sandbox (TWIN_SANDBOXED), since the
compiler is somebody else's. The same seeds are run with the first release too: where that agreed with rustc and a fork doesn't, the
fork has a new fault, or has found another reading of what Rust leaves open. The interpreter and the reference aren't asked here."""
from __future__ import annotations

import importlib
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import build_c, execute, random_src
from .gens.say import to_x
from .kfb import key, make_twin

GAPS = ["linear", "float", "threads", "lifetimes", "macros", "library"]
TOPICS = ["named", "threads", "numbers", "captures", "comparisons", "constants", "files", "inference", "library", "lifetimes", "names", "objects",
          "opaque", "pointers", "text", "values"]
SOURCES = [f"gap:{g}" for g in GAPS] + [f"random-topic:{t}" for t in TOPICS]


def judge(c: dict, x: dict) -> str:
    if c.get("refused"):
        return "refused by both" if x.get("refused") else "refused by Rattle"
    return "refused by rustc" if x.get("refused") else "agree" if key(c) == key(x) else "differ"


def one(job: tuple[str, int, str]) -> dict:
    source, seed, work = job
    kind, name = source.split(":")
    w = Path(work) / f"{kind}-{name}-{seed}"
    w.mkdir(parents=True, exist_ok=True)
    row = {"source": source, "seed": seed}
    try:
        if kind == "gap":
            gen = importlib.import_module(f"twinrattle.gens.{name}")
            src = gen.generate(seed)
            (w / "prog.rs").write_text(src)
            (w / "twin.rs").write_text(gen.twin(seed) if hasattr(gen, "twin") else make_twin(to_x(src)))
            r = build_c.build(w / "prog.rs", w / "c", crate="cases")
            c = execute.run_binary(w / "c", b"") if r.returncode == 0 else {"refused": (r.stderr.strip().splitlines() or ["?"])[0][:200]}
            r = subprocess.run(["rustc", "-O", "--edition", "2021", "--crate-name", "twin", "-o", str(w / "x"), str(w / "twin.rs")], capture_output=True, text=True)
            x = execute.run_binary(w / "x", b"") if r.returncode == 0 else {"refused": r.stderr.strip()[:200]}
        else:
            pr = random_src.prune(random_src.generate(seed, name), w)
            row |= {"cases": pr.get("cases"), "lines": sum(bool(l.strip()) for l in pr["base"]), "panicked": len(pr.get("panicked") or [])}
            if not pr["ok"]:
                gone = {"refused": pr.get("error", "")[-200:]}
                c, x = (gone, {}) if pr.get("side") != "X" else ({}, gone)
            else:
                c, x = execute.run_binary(w / "c", b""), execute.run_binary(w / "x", b"")
        row |= {"answer": judge(c, x), "C": c, "X": x}
    except Exception as e:  # noqa: BLE001 — recorded: the program has no verdict
        row |= {"answer": "error", "error": repr(e)[:300]}
    if row["answer"] in ("agree", "refused by rustc"):
        subprocess.run(["rm", "-rf", str(w)])
    return row


def main(argv: list[str]) -> int:
    out, seed, n, only = Path(argv[0]), int(argv[1]), int(argv[2]), argv[3:]
    work = out.parent / (out.stem + "-programs")
    done = {(r["source"], r["seed"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    jobs = [(s, k, str(work)) for k in range(seed, seed + n) for s in SOURCES if (not only or s in only) and (s, k) not in done]
    with ProcessPoolExecutor(4) as pool, out.open("a") as fh:
        for r in pool.map(one, jobs):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fh.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
