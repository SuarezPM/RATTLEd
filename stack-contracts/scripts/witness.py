"""In the sandbox: asks the prover, from contracts alone, whether the original function can give the changed one's answer on one input.
A helper calls the function on literals and has to prove that the answer isn't the wrong one. usage: witness.py RUNS OUT CRATE [NAME...]"""
import json, os, re, shutil, sys, tempfile, time
from pathlib import Path
K, P, W = (os.environ[x] for x in "KPW")
sys.path[:0] = [P, W]
import cargo_rattle as cr

runs, out, crate, names = sys.argv[1], Path(sys.argv[2]), sys.argv[3], sys.argv[4:]
if not names: names = dict((a, json.loads(b)) for a, b in (l.split("\t") for l in open(W + "/open.txt")))[crate]
PORTION = int(os.environ.get("PORTION", 40))


from helper import helper, No
rows = [json.loads(l) for l in open(runs)]
base = {x["name"]: x for x in rows if x["number"] == 0 and x["crate"] == crate}
here = Path(tempfile.mkdtemp(dir=W + "/tmp")); shutil.copytree(W + "/s/pub", here / "s", symlinks=True)
os.chdir(here / "s" / crate)
work = here / "out"; work.mkdir()
held = []
cr.cmd_strength = held.append  # the command's own reading of its options
argv, sys.argv = sys.argv, ["cargo-rattle", "strength"]
try: cr.main()
except SystemExit: pass
args = held[0]
job = cr._Strength(args, work)
wanted = cr.pick_targets(job.project, args, "prove"); order = cr.crate_order(job.project, wanted)
for n in order: job.prepare(job.project.crates[n])
for n in order:
    c = job.items[n]["crate"]
    for path in sorted((c.folder / "src").rglob("*.rt")): job.pristine[n, path] = path.read_text()
for n in order:
    job.interfaces(n)
    if n not in wanted:
        job.write(n, []); s, t = job.check_crate(n, False); assert s == 0, t[:2000]
me = wanted[0]; folder = job.items[me]["crate"].folder; root = job.items[me]["crate"].root
fns = {(r["name"], k): r for r in json.load(open(W + "/fns.json")) if r["crate"] == crate for k in r["changes"]}
helpers, about = [], {}
for x in rows:
    if x["crate"] != crate or not x["number"] or not x.get("count") or (names and x["name"] not in names): continue
    r = fns[x["name"], x["number"]]; path = folder / r["file"]
    if not path.exists(): path = root
    mod = "" if path == root else path.stem + "-"
    k = 0
    for i, bad in sorted(x["differs"].items(), key=lambda kv: len(str(base[x["name"]]["cases"][int(kv[0])]) + kv[1])):
        if bad.startswith(("stops", "hang")) or k == 2: continue
        h = f"strength_w_{x['number']}_{i}"
        try: src = helper(h, base[x["name"]]["cases"][int(i)], base[x["name"]]["base"][i], bad, mod)
        except No as e: print("skipped", x["name"], x["number"], e); continue
        for n, t in ((h, src), (h + "_c", helper(h + "_c", base[x["name"]]["cases"][int(i)], base[x["name"]]["base"][i], bad, mod, True))):
            helpers.append((n, path, len(job.pristine[me, path]), t, mod + n)); about[n] = (x["name"], x["number"], i)
        k += 1
print(len(helpers), "helpers", flush=True)
canary = cr._st_canary(root, len(job.pristine[me, root]))
with out.open("a") as f:
    for a in range(0, len(helpers), PORTION):
        t = time.time(); some = helpers[a:a + PORTION]
        proved, failed, goals = job.judge(me, canary + some)
        assert "strength_canary_det" in goals, "the lax contract wasn't refused"
        for h in some:
            f.write(json.dumps({"crate": crate, "name": about[h[0]][0], "number": about[h[0]][1], "case": about[h[0]][2], "control": h[0].endswith("_c"), "proved": h[0] in proved, "why": str(failed.get(h[0]))[:300], "source": h[3]}, ensure_ascii=False) + "\n")
        f.flush(); print(a, len(some), "proved", sum(h[0] in proved and h[0][-2:] != "_c" for h in some), "of", sum(h[0][-2:] != "_c" for h in some), "controls proved", sum(h[0] in proved and h[0][-2:] == "_c" for h in some), f"{time.time() - t:.0f}s", flush=True)
shutil.rmtree(here, ignore_errors=True)
