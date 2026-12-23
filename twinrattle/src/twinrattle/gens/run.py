"""TR-T022…T025: run a generator's programs through C (build + sandboxed run), I (`rattle mir` + `interpret`) and X
(rustc on the auto twin), one row per program. Usage: python -m twinrattle.gens.run GEN N SEED WORK OUT.jsonl"""
import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path

from .. import build_c, build_mir, execute
from ..kfb import make_twin
from .say import to_x


def one(gen, seed: int, work: Path, libs: list[Path]) -> dict:
    w = work / f"p{seed}"
    w.mkdir(parents=True, exist_ok=True)
    src = gen.generate(seed)
    prog = w / "prog.rs"
    prog.write_text(src)
    row = {"seed": seed, "lines": src.count("\n")}
    r = build_c.build(prog, w / "c", crate="cases")
    row["C_accepted"] = r.returncode == 0
    if r.returncode != 0:
        row["C_refused"] = (r.stderr.strip().splitlines() or ["?"])[0][:300]
        return row
    c = execute.run_binary(w / "c", b"")
    row["C"] = {k: c.get(k) for k in ("status", "signal", "stdout_sha256")}
    if getattr(gen, "REPEATS", 1) > 1:  # nondeterminism check (threads): the same stdout on every run
        again = [execute.run_binary(w / "c", b"").get("stdout_sha256") for _ in range(gen.REPEATS - 1)]
        row["C_repeat_same"] = all(h == row["C"]["stdout_sha256"] for h in again)
    m = build_mir.mir("cases", prog, w / "prog.mir", build_mir.LIBS)
    if m.returncode == 0:
        i = build_mir.interpret(libs, w / "prog.mir", w / "i.out")
        row["I"] = {"rc": i["rc"], "ended": i["ended"][:120], "stdout_sha256": hashlib.sha256(i["stdout"]).hexdigest(),
                    "stderr": i["stderr"][:200]}
    else:
        row["I"] = {"mir_refused": (m.stderr.strip().splitlines() or ["?"])[0][:200]}
    twin = w / "twin.rs"
    twin.write_text(gen.twin(seed) if hasattr(gen, "twin") else make_twin(to_x(src)))
    x = subprocess.run(["rustc", "-O", "--edition", "2021", "--crate-name", "twin", "-o", str(w / "x"), str(twin)],
                       capture_output=True, text=True)
    if x.returncode == 0:
        o = execute.run_binary(w / "x", b"")
        row["X"] = {k: o.get(k) for k in ("status", "signal", "stdout_sha256")}
        row["C_eq_X"] = row["C"] == row["X"]
    else:
        row["X_refused"] = x.stderr.strip()[:300]
    return row


def main(argv=None) -> int:
    a = argv or sys.argv[1:]
    gen = importlib.import_module(f"twinrattle.gens.{a[0]}")
    n, seed0, work, out = int(a[1]), int(a[2]), Path(a[3]), Path(a[4])
    work.mkdir(parents=True, exist_ok=True)
    libs = build_mir.library(work)
    rows = []
    with out.open("w") as fh:
        for k in range(n):
            row = {"generator": a[0], **one(gen, seed0 + k, work, libs)}
            rows.append(row)
            fh.write(json.dumps(row) + "\n")
            fh.flush()
    acc = [r for r in rows if r["C_accepted"]]
    i_clean = [r for r in acc if r.get("I", {}).get("rc") == 0]
    print(json.dumps({"generator": a[0], "programs": n, "C_accepted": len(acc), "I_clean": len(i_clean),
                      "C_eq_X": sum(1 for r in acc if r.get("C_eq_X")), "X_refused": sum(1 for r in acc if "X_refused" in r),
                      **({"C_repeat_same": sum(1 for r in acc if r.get("C_repeat_same"))} if getattr(gen, "REPEATS", 1) > 1 else {})}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
