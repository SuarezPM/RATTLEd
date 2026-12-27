"""Checks the answers of data/answers.jsonl.gz again with the prover, and asks no model. usage: recheck.py ANSWERS OUT [CRATE...]
P is the release package, K the checkout and W a folder to work in, where strength.py has already laid the copies (see README.md).
Refutations: each has to be accepted for the wrong result, and the same proof refused for the right one.
Allowed changes: the changed crate has to be proved with the proofs given here, from nothing."""
import collections, gzip, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
P, K, W = (os.environ[x] for x in "PKW"); HERE = Path(__file__).resolve().parent
rows = [json.loads(l) for l in gzip.open(sys.argv[1], "rt")]; out = open(sys.argv[2], "w"); only = sys.argv[3:]
WORKERS = int(os.environ.get("WORKERS", 4)); tally = collections.Counter()


class Session:
    def __init__(self, crate):
        self.dir = Path(W) / f"recheck-{os.getpid()}-{crate.replace(chr(47), chr(45))}"; [(self.dir / d).mkdir(parents=True, exist_ok=False) for d in ("req", "res")]
        self.p = subprocess.Popen([sys.executable, str(HERE / "serve4.py"), crate, str(self.dir), str(WORKERS)], stdout=subprocess.DEVNULL); self.n = 0

    def ask(self, q):
        self.n += 1; name = f"{self.n:05d}-{time.monotonic_ns()}.json"; t = self.dir / "req" / (name + ".tmp"); t.write_text(json.dumps(q)); t.rename(self.dir / "req" / name)
        while not (self.dir / "res" / name).exists():
            if self.p.poll() is not None: raise SystemExit("the session ended")
            time.sleep(0.1)
        return json.loads((self.dir / "res" / name).read_text())

    def close(self): (self.dir / "req/stop").write_text(""); self.p.wait()


def refute(s, x):
    """The helper is in the file of the function; for `Gcm`, in the crate `aes`, whose cipher keeps the trait's contract."""
    name = re.search(r"fn (\w+)\(", x["helper"])[1]; crate = HOST(x); root = {"crypto/aes": "aes", "crypto/gcm": "gcm", "crypto/aead": "aead", "crypto/tls": "tls", "crypto/aesgcm": "aesgcm"}
    file = "src/aes.rt" if crate != x["crate"] else x["file"]; mod = Path(file).stem + "-" if crate in root else ""; full = mod + name
    q = {"kind": "cert", "file": file, "name": name, "full": full, "source": x["helper"]}
    if "certificate" in x:
        c = x["certificate"]; put = lambda t: t.strip().replace("HELPER", full); body = re.sub(rf"^(?:{re.escape(full)}-prove\s+)?", "", put(c["body"])); pkg = PACKAGE[crate]
        q["imports"] = f"from Rattle.{pkg}.crate.needs use {full}-prove-goal\n" + put(c["imports"])
        q["text"] = put(c["lemmas"]) + f"\n\npub {full}-prove {{𝓁}} : {full}-prove-goal {{𝓁}}\n" + (f"unfolding {c['unfolding'].strip().replace(',', ' ')}\n" if c["unfolding"].strip() else "") + f"{full}-prove {body}\n"
    return s.ask(q)["status"] == 0


def HOST(x): return "crypto/aes" if x["crate"] == "crypto/gcm" and "gcm::gcm::" in x.get("helper", "") else x["crate"]
PACKAGE = {c: json.loads((Path(W) / "s/pub" / c / "Rattle.json").read_text())["name"] for c in {x["crate"] for x in rows}}
for crate in sorted({HOST(x) for x in rows}):
    todo = [x for x in rows if HOST(x) == crate and x.get("answer") in ("forbidden", "allowed") and ("helper" in x or "proofs" in x) and (not only or crate in only)]
    if not todo: continue
    start, s = time.time(), Session(crate)

    def one(x):
        if x["answer"] == "allowed":
            r = s.ask({"kind": "crate", "number": x["number"], "files": x["proofs"], "nothing": True}); return x, r["status"] == 0 and r.get("nothing") == "passed"
        return x, refute(s, x)
    with ThreadPoolExecutor(WORKERS) as pool:
        for x, ok in pool.map(one, todo):
            tally[x["answer"], ok] += 1; out.write(json.dumps({"crate": x["crate"], "number": x["number"], "answer": x["answer"], "again": ok}) + "\n"); out.flush()
    s.close(); print(crate, len(todo), dict(tally), f"{time.time() - start:.0f} s", flush=True)
print("all again" if not any(not ok for _, ok in tally) else "NOT ALL")
