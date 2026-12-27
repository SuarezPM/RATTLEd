"""In the sandbox: runs each changed function and the original on the same inputs. usage: runs.py OUT CASES JOBS [CRATE...]"""
import json, os, re, resource, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
K, P, W = (os.environ[x] for x in "KPW")
sys.path[:0] = [K + "/stack", W]
import inputs, proof_controls as pc
from strength_open import opened
out, n, jobs, only = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
LIB = "core,os,access,heap,global,alloc,std"
STACK = Path(K) / "stack"
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))  # a stop is quick then, and no memory image is written


GIVEN = json.loads(os.environ["GIVEN"]) if "GIVEN" in os.environ else None  # a change and inputs that somebody proposes


def closure(crate):
    """The crates below, dependencies first."""
    order = []
    def go(c):
        for o in c.below()[0]:
            go(pc.Crate(o))
        if c.name not in [x.name for x in order]:
            order.append(c)
    go(crate)
    return order


def build(roots, exe):
    args = [f"{P}/rattle", "build", "--unproved", "--crate-name", roots[-1][0], "--output", str(exe), "--library-crates", LIB, "--threads", "1"]
    args += [f"{l}={P}/std/{l}.rti" for l in LIB.split(",")] + [f"{a}={r},core,std" + "".join("," + d for d in deps) for a, r, deps in roots]
    s = subprocess.run(args, capture_output=True, text=True, timeout=120)
    return None if s.returncode == 0 else (s.stdout + s.stderr)[-3000:]


def driver(cs):
    t = "\n// --- the driver\n"
    for i, (setup, call, see) in enumerate(cs):
        body = "\n    ".join(setup) + "\n    " + (f"let r = {call};" if any(re.match(r"&?r\b", s) for s in see) else f"{call};")
        t += f"#[unconfined]\nfn pbw_case_{i}() {{\n    {body}\n" + "".join(f'    println!("{k}={{:?}}", {s});\n' for k, s in enumerate(see)) + "}\n"
    arms = "".join(f"            {i} => pbw_case_{i}(),\n" for i in range(len(cs)))
    return t + f"#[unconfined]\npub fn pbw_run(from: usize) {{\n    let mut i = from;\n    while i < {len(cs)} {{\n        println!(\"@{{}}\", i);\n        match i {{\n{arms}            _ => {{}}\n        }}\n        i += 1;\n    }}\n    println!(\"@end\");\n}}\n"


MAIN = '\n#[unconfined]\nfn main() {{\n    let from: usize = match std::env::args().nth(1) {{ Some(s) => s.parse().unwrap_or(0), None => 0 }};\n    {}pbw_run(from);\n}}\n'


def run(exe, count, limit):
    """What each case prints; `panic: ..` or `hang` where it ends."""
    res, at, bad, hung = {}, 0, 0, 0
    while at < count and bad < 8 and hung < 2:
        try:
            s = subprocess.run([str(exe), str(at)], capture_output=True, timeout=limit)
            o, e, how = s.stdout.decode("utf-8", "replace"), s.stderr.decode("utf-8", "replace"), f"stops ({s.returncode}): "
        except subprocess.TimeoutExpired as x:
            o, e, how = (x.stdout or b"").decode("utf-8", "replace"), "", "hang"; hung += 1
        parts = re.split(r"^@(\w+)\n?", o, flags=re.M)[1:]
        got = list(zip(parts[::2], parts[1::2]))
        for i, t in got:
            if i != "end": res[int(i)] = t.strip()
        if got and got[-1][0] == "end": break
        if not got: return {at: "no output: " + e[:200]}
        last = int(got[-1][0]); res[last] = how + e.strip()[:200]; at = last + 1; bad += 1
    return res


def ease(t):
    t = re.sub(r"(pub struct (?:Traffic|Early|Handshake|Main)Secret\()\[", r"\1pub [", t)
    return t.replace("#[derive(Clone, Debug, PartialEq, Eq)]\npub struct Request", "#[derive(Clone, Debug, PartialEq, Eq, Drop)]\npub struct Request")


def some(diff, cs, base, got):
    """Up to six of the inputs that differ: the shortest of each way to differ (as Some to None), then the shortest."""
    short, way = sorted(diff, key=lambda i: len(str(cs[i])) + len(got[i])), {}
    for i in short:
        way.setdefault((base[i][:6], got[i][:6]), i)
    return (list(way.values())[:5] + [i for i in short if i not in way.values()])[:6]


def one(r):
    crate = pc.Crate(STACK / r["crate"]); host = crate
    if r["crate"] == "crypto/gcm" and (r["name"].startswith("Gcm") or r["name"].startswith("counter")):
        host = pc.Crate(STACK / "crypto/aes")
    cs = GIVEN["cases"] if GIVEN else inputs.cases(r["crate"], r["name"], r["head"], n)
    top = Path(tempfile.mkdtemp(dir=W + "/tmp"))
    try:
        roots = []
        for c in closure(host):
            d = top / c.name; shutil.copytree(c.folder / "src", d / "src")
            if c.name in (crate.name, host.name): opened(d)
            roots.append((c.name, d / c.root.relative_to(c.folder), [pc.Crate(o).name for o in c.below()[0]]))
        hroot = roots[-1][1]
        f = top / crate.name / r["file"]; h = f if host is crate else top / "aes/src/aes.rt"
        mod = "" if h == hroot else h.stem + "::"
        clean = f.read_text()
        for g in top.glob("*/src/*.rt"):  # so that the driver can make and drop these
            g.write_text(ease(g.read_text()))
        def lay(text):
            text = ease(text)
            f.write_text(text + (driver(cs) if h == f else "") + (MAIN.format(mod) if h == f and h == hroot else ""))
        if h != f: h.write_text(h.read_text() + driver(cs))
        if h != hroot: hroot.write_text(hroot.read_text() + MAIN.format(mod))
        clock = time.time(); lay(clean)
        why = build(roots, top / "x")
        if why: return [{"crate": r["crate"], "name": r["name"], "number": None, "error": why}]
        t = time.time(); base = run(top / "x", len(cs), 60); took = time.time() - t
        res = [{"crate": r["crate"], "name": r["name"], "number": 0, "cases": cs, "base": base, "seconds": round(took, 2)}]
        # the changes, planted in the text as it is in the crate and then opened the same way
        planted = {c.number: (p, x, c) for p, x, c in pc.planted(crate, ["*"], [], pc.KINDS[:5], ("own", "trait", "none")) if c.number in r["changes"] and (not GIVEN or c.number == GIVEN["number"])}
        for k, (p, x, c) in planted.items():
            p2 = top / "one" / r["file"]; p2.parent.mkdir(parents=True, exist_ok=True); p2.write_text(pc.with_change(x, c)); opened(top / "one")
            lay(p2.read_text())
            row = {"crate": r["crate"], "name": r["name"], "number": k, "kind": c.kind, "what": c.what, "line": x[:c.start].count("\n") + 1}
            why = build(roots, top / "y")
            if why: row["error"] = why[-600:]
            else:
                got = run(top / "y", len(cs), max(1.0, 6 * took))
                diff = [i for i in base if i in got and got[i] != base[i]]
                row["differs"] = {i: got[i][:20000] for i in some(diff, cs, base, got)}; row["count"] = len(diff); row["asked"] = len(cs)
            res.append(row)
        res[0]["wall"] = round(time.time() - clock, 1)
        return res
    except Exception as x:
        return [{"crate": r["crate"], "name": r["name"], "number": None, "error": repr(x)}]
    finally:
        shutil.rmtree(top, ignore_errors=True)


fns = [r for r in json.load(open(W + "/fns.json")) if (GIVEN["number"] in r["changes"] and r["crate"] == only[0] if GIVEN else not only or r["crate"] in only or r["name"] in only)]
start = time.time()
with ThreadPoolExecutor(jobs) as pool, out.open("w") as h:
    for done in as_completed([pool.submit(one, r) for r in sorted(fns, key=lambda r: -len(r["changes"]))]):
        rows = done.result()
        for x in rows: h.write(json.dumps(x, ensure_ascii=False) + "\n")
        h.flush()
        bad = [x for x in rows if "error" in x]; ch = [x for x in rows if x.get("number")]
        hits = [x for x in rows if x["number"] == 0 and any(v.startswith(("stops", "hang", "no out")) for v in x["base"].values())]
        print(rows[0]["crate"], rows[0]["name"], f"{sum(bool(x.get('count')) for x in ch)}/{len(ch)} differ", "ERROR " + bad[0]["error"][:700] if bad else "", "ORIGINAL STOPS " + str([(i, v) for i, v in hits[0]["base"].items() if v.startswith(("stops", "hang", "no out"))][:2]) if hits else "", flush=True)
print(f"{time.time() - start:.0f} s")
