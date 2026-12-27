"""In the sandbox: answers requests about one crate until `stop`. usage: serve4.py CRATE WORK WORKERS
kind `cert`: a helper (its statement is the harness's) with an answer in proofs/Lib.antt, checked against the crate's contracts.
kind `crate`: the changed crate with these files of proofs/, proved whole."""
import json, os, queue, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
K, P, W = (os.environ[x] for x in "KPW")
sys.path[:0] = [P, W, K + "/stack"]
import cargo_rattle as cr, proof_controls as pc

crate, work, workers = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3])
held = []; cr.cmd_strength = held.append; sys.argv = ["cargo-rattle", "strength"]
try: cr.main()
except SystemExit: pass
lock = threading.Lock()


class Certs:
    """A copy of the tree with the contracts of the crates below done once."""
    def __init__(self):
        self.here = Path(tempfile.mkdtemp(dir=work)); shutil.copytree(W + "/s/pub", self.here / "s", symlinks=True); (self.here / "out").mkdir()
        with lock:
            os.chdir(self.here / "s" / crate)
            self.job = job = cr._Strength(held[0], self.here / "out"); wanted = cr.pick_targets(job.project, held[0], "prove"); order = cr.crate_order(job.project, wanted)
        for n in order: job.prepare(job.project.crates[n])
        for n in order:
            for p in sorted((job.items[n]["crate"].folder / "src").rglob("*.rt")): job.pristine[n, p] = p.read_text()
        for n in order:
            job.interfaces(n)
            if n not in wanted: job.write(n, []); job.check_crate(n, False)
        self.me = wanted[0]; self.folder, self.root = job.items[self.me]["crate"].folder, job.items[self.me]["crate"].root
        self.lib = self.folder / "proofs/Lib.antt"; self.old = self.lib.read_text() if self.lib.exists() else None

    def __call__(self, q):
        path = self.folder / q["file"]
        if not path.exists(): path = self.root
        lines = (self.old or "").splitlines(); k = next(i for i, l in enumerate(lines) if l.startswith("mod proofs")) + 1
        while k < len(lines) and re.match(r"\s+\S.*where\s*$|\s+where", lines[k]): k += 1
        self.lib.write_text("\n".join(lines[:k] + [q.get("imports", "")] + lines[k:]) + "\n\n" + q.get("text", "") + "\n")
        try:
            self.job.write(self.me, [(q["name"], path, len(self.job.pristine[self.me, path]), q["source"], q["full"])])
            s, t = self.job.check_crate(self.me, True, [q["full"]])
        finally:
            self.lib.write_text(self.old)
        return {"status": s, "text": t.replace(str(self.here), "")[:40000]}


folder = (Path(K) / "stack" / crate).resolve()
c, kit = pc.Crate(folder), pc.Kit(Path(P))
found = {x.number: (p, t, x) for p, t, x in pc.planted(c, ["*"], [], pc.KINDS, ("own", "trait", "none"))}
prover = pc.Prover(kit, c, Path(tempfile.mkdtemp(dir=work)), workers, 2); prover.honest()


def whole(q):
    here = Path(tempfile.mkdtemp(dir=work))
    try:
        file, text, change = found[q["number"]]; top = c.root.relative_to(c.folder).parts[0]
        shutil.copytree(c.folder / top, here / "src" / top)
        (here / "src" / file.relative_to(c.folder)).write_text(pc.with_change(text, change), encoding="utf-8")
        shutil.copytree(c.folder / "proofs", here / "proofs")
        for name, new in q["files"].items():
            f = here / "proofs" / name; assert ".." not in name; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(new, encoding="utf-8")
        prover.prepare(here / "out"); root = here / "src" / c.root.relative_to(c.folder)
        step = prover.prove(root, here / "out", 2, 300, proofs=here / "proofs")
        out = {"status": step.status, "text": step.text[:40000]}
        if step.status == 0 and q.get("nothing"):
            out["nothing"] = str(prover.from_nothing(root, here / "clean", 2, here / "proofs") or "passed")[:3000]
        return out
    finally:
        shutil.rmtree(here, ignore_errors=True)


def tried(q):
    """What both versions give on an input that the model proposes."""
    out = Path(tempfile.mktemp(dir=work, suffix=".jsonl"))
    s = subprocess.run([sys.executable, W + "/runs.py", str(out), "1", "1", crate], env={**os.environ, "GIVEN": json.dumps({"number": q["number"], "cases": [q["case"]]})}, capture_output=True, text=True, timeout=200)
    rows = [json.loads(l) for l in out.open()] if out.exists() else []
    out.unlink(missing_ok=True)
    return {"status": s.returncode, "rows": rows, "text": s.stderr[-1500:]}


todo = queue.Queue()
def loop():
    certs = Certs()
    print("worker", flush=True)
    while True:
        p = todo.get()
        start = time.time()
        try: q = json.loads(p.read_text()); out = certs(q) if q["kind"] == "cert" else tried(q) if q["kind"] == "try" else whole(q)
        except BaseException as x: out = {"status": "crash", "text": repr(x)[:3000]}
        out["seconds"] = round(time.time() - start, 1)
        t = work / "res" / (p.name + ".tmp"); t.write_text(json.dumps(out, ensure_ascii=False)); t.rename(work / "res" / p.name)


for _ in range(workers): threading.Thread(target=loop, daemon=True).start()
print("honest", prover.first, prover.second, flush=True)
(work / "ready").write_text("")
seen, idle = set(), time.time()
while not (work / "req/stop").exists() and time.time() - idle < 1500:
    for p in sorted((work / "req").glob("*.json")):
        if p.name not in seen: seen.add(p.name); idle = time.time(); todo.put(p)
    time.sleep(0.1)
