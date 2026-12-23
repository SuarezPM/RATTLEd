"""TR-T031: rebuilds TR-D6 rows and says which case differs. triage_d6.py TOPIC:SEED…  (needs PYTHONPATH=twinrattle/src and the lab's python)
For each: C's output, rustc -O's, rustc -O0's (all in the sandbox), the first differing line, and the source of its case."""
import json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from rattle_lab import sandbox
from twinrattle import random_src  # noqa
HERE = Path(__file__).resolve().parents[2] / "lab/scratch/tr-d6"
def run(w, b):
    (w / f"s-{b}").mkdir(exist_ok=True)
    o = subprocess.run(sandbox.build([str(w / b)], w / f"s-{b}", mem_gib=2, ro=[w]), capture_output=True, timeout=120).stdout
    (w / f"{b}.out").write_bytes(o); return o.decode(errors="replace").splitlines()
def one(spec):
    topic, seed = spec.split(":"); w = HERE / seed
    if not (w / "x").exists():
        r = subprocess.run([sys.executable, "-m", "twinrattle.cli", "random", "--seed", seed, "--topic", topic, "--work", str(w)], capture_output=True, text=True)
        if not (w / "x").exists(): return {"spec": spec, "error": r.stderr[-300:]}
    t = (w / "twin.rs").read_text()
    (w / "mark.rs").write_text(re.sub(r"^(\s*)(case\d+)::run\(\);", r'\1println!("@\2"); \2::run();', t, flags=re.M))
    lib = f"support={w}/libsupport.rlib"
    for out, src, opt in (("mark", "mark.rs", ["-O"]), ("x0", "twin.rs", ["-C", "opt-level=0"])):
        r = subprocess.run(["rustc", *opt, "-C", "overflow-checks=on", "--edition", "2024", "--crate-name", out, "--extern", lib, "-o", str(w / out), str(w / src)], capture_output=True, text=True)
        if r.returncode: return {"spec": spec, "error": out + r.stderr[-300:]}
    c, x, x0 = run(w, "c"), run(w, "x"), run(w, "x0")
    owner, case = [], None
    for l in run(w, "mark"):
        if l.startswith("@"): case = l[1:]
        else: owner.append(case)
    d = [i for i, (a, b) in enumerate(zip(c, x)) if a != b]
    n = d[0] if d else min(len(c), len(x))
    case = owner[n] if n < len(owner) else None
    m = re.search(rf"mod {case} \{{.*?(?=\nmod case\d+ \{{|\nfn main|\npub mod case)", t, re.S)
    (w / "case.rs").write_text(m.group(0) if m else "")
    return {"spec": spec, "case": case, "line": n + 1, "C": c[n:n+3], "X": x[n:n+3], "O0 agrees with C": x0 == c, "O0 agrees with O": x0 == x, "same lines as multiset": sorted(c) == sorted(x), "lines": [len(c), len(x)], "differing": len(d), "cases": sorted({owner[i] for i in d if i < len(owner)}) [:4]}
with ThreadPoolExecutor(5) as p, (HERE / "many.jsonl").open("w") as fh:
    for r in p.map(one, sys.argv[1:]):
        fh.write(json.dumps(r, ensure_ascii=False) + "\n"); fh.flush(); print(json.dumps(r, ensure_ascii=False)[:420])
