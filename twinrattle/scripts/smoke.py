"""Kick-the-tires (TR-T042): one case or statement for each kind of evidence. It exits with 1 if anything isn't as the paper has it.

Three programs of Rattle's reference suite through R, C and I; two known faults through C and rustc; and one Rung A proof, with its controls."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from twinrattle import batch, build_c, build_mir, build_r, execute, kfb, reference

REPO = Path(__file__).resolve().parents[1]
ITEMS = ["KFB-014", "KFB-066"]
ok = True


def say(what: str, good: bool, more: str = "") -> None:
    global ok
    ok &= good
    print(f"[{time.strftime('%H:%M:%S')}] {'ok  ' if good else 'FAIL'} {what} {more}", flush=True)


def programs(work: Path, with_r: bool) -> None:
    progs = [p for p in reference.programs() if "declared" not in p.read_text()][:3]
    main = batch.generate(progs, reference.H / "helpers", work)
    r = build_c.build(main, work / "program_c")
    say("C builds the batch", r.returncode == 0, r.stderr[-300:] if r.returncode else "")
    if r.returncode:
        return
    libs = build_mir.library(work)
    for i, mir, err in build_mir.per_case(work, len(progs)):
        want, name = reference.expected(progs[i]), f"{progs[i].parent.name}/{progs[i].name}"
        o = execute.run_binary(work / "program_c", batch.selector(i))
        say(f"C  {name}", reference.same(f"{o['stdout_excerpt']} returns {o['status']}", want))
        m = build_mir.interpret(libs, mir, work / f"out{i}") if mir else {"stdout": b"", "ended": err}
        say(f"I  {name}", reference.same(m["stdout"].decode() + m["ended"].replace("returned", "returns"), want))
    if with_r:
        res = build_r.build(work, work / "work", jobs=4, job_memory=6)
        say("R builds the batch (stage0)", res["rc"] == 0 and not res["skipped_cases"], res["stderr"][-300:] if res["rc"] else "")
        for i, p in enumerate(progs if res["rc"] == 0 else []):
            o = execute.run_binary(work / "program_r", batch.selector(i))
            say(f"R  {p.parent.name}/{p.name}", reference.same(f"{o['stdout_excerpt']} returns {o['status']}", reference.expected(p)))


def faults(work: Path) -> None:
    for k in ITEMS:
        d = work / "items" / k
        shutil.copytree(REPO / "kfb" / "items" / k, d)  # run_item writes meta.json
        want = json.loads((d / "meta.json").read_text())["outcomes"]
        m = kfb.run_item(d, work)
        say(f"known fault {k}", m["status"] == "reproduced" and m["outcomes"] == want, str({s: o.get("status") for s, o in m["outcomes"].items()}))


def rung_a() -> None:
    d = REPO / "tv" / "example"
    for f, good in (("Good", True), ("Bad", False)):
        n = len(re.findall(r"= refl$", (d / "src" / f"{f}.antt").read_text(), re.M))
        r = subprocess.run([str(build_r.ANTT), "check", "--no-cache", f"src/{f}.antt"], cwd=d, capture_output=True, text=True)
        a, b = map(int, re.search(r"(\d+) declaration\(s\) admitted, (\d+) rejected", r.stdout + r.stderr).groups())
        say(f"Rung A: {n} {'statements proved' if good else 'wrong statements refused'}", (a - 1, b) == ((n, 0) if good else (0, n)), "" if a else r.stderr[:300] + r.stdout[:300])  # and `ids`


with tempfile.TemporaryDirectory(prefix="tr-smoke-") as td:
    faults(Path(td) / "kfb")
    rung_a()
    programs(Path(td) / "ref", "--no-r" not in sys.argv)
sys.exit(not ok)
