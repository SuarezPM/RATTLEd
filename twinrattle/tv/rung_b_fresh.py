"""TR-T037: checks what rung_b.py proved again, from an empty cache, and then with antt-core, whose kernel is another one.
Usage: rung_b_fresh.py OUT ANTT-CORE [JOBS] — it reads OUT/results.jsonl and writes OUT/fresh.json. The cache goes to OUT/cache."""
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from twinrattle.build_r import ANTT

out, core = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
jobs = int(sys.argv[3]) if len(sys.argv) > 3 else 4
cache = out / "cache"
if cache.exists() and any(cache.iterdir()):
    sys.exit(f"{cache} isn't empty: give a new folder")
cache.mkdir(exist_ok=True)
rows = [json.loads(x) for x in (out / "results.jsonl").read_text().splitlines()]
proved = {r["reference"]: r for r in rows if r["status"] == "proved"}
files = []
for f in sorted((out / "src").glob("F*.antt"), key=lambda f: int(f.stem[1:])):
    if int(re.search(r"code_at (\d+)", f.read_text())[1]) in proved:
        files.append(f.stem)
if len(files) != len(proved):
    sys.exit(f"{len(proved)} rows but {len(files)} files")
env = os.environ | {"ANTT_CACHE_DIR": str(cache)}


def check(f: str) -> dict:
    t = time.time()
    r = subprocess.run([str(ANTT), "check", f"src/{f}.antt"], cwd=out, capture_output=True, text=True, env=env)
    return {"file": f, "exit": r.returncode, "s": round(time.time() - t, 1)}


t0 = time.time()
first = check(files[0])
with ThreadPoolExecutor(jobs) as pool:
    checked = [first, *pool.map(check, files[1:])]
# A checked file is stored whole only if another imports it, and antt-core reads whole files.
names = {f: re.findall(r"^pub ((?:same|tables|defined)\d*) :", (out / f"src/{f}.antt").read_text(), re.M) for f in files}
assert all(len(n) >= 2 and "defined" in n for n in names.values())
(out / "src/All.antt").write_text("".join(f"from Build.{f} use " + ", ".join(f"{n} as {n}_{f}" for n in names[f]) + "\n" for f in files))
lib = out / "src/Lib.antt"
if "pub mod All\n" not in lib.read_text():
    lib.write_text(lib.read_text() + "pub mod All\n")
checked.append(check("All"))
res = {"proved": len(files), "accepted from an empty cache": sum(c["exit"] == 0 for c in checked[:-1]), "s": round(time.time() - t0, 1), "refused": [c for c in checked if c["exit"]]}
t0 = time.time()
show = [x for f in files for n in names[f] for x in ("--show", f"Build.{f}.{n}")]
r = subprocess.run([str(core), "-j", str(jobs), "--hashes", "--allow-native-ext", "nat,char,string", *show, str(cache)], capture_output=True, text=True)
(out / "core.log").write_text(r.stdout + r.stderr)
res |= {"antt-core exit": r.returncode, "antt-core s": round(time.time() - t0, 1), "antt-core says": (r.stdout + r.stderr).strip().splitlines()[-1][:300]}
(out / "fresh.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
sys.exit(r.returncode or bool(res["refused"]))
