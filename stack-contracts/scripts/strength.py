"""In the sandbox: `cargo rattle strength` over the crates, as they are and in a copy where every free or inherent `fn` with a contract is `pub`.
usage: strength.py OUT JOBS CRATE..."""
import json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, os.environ["K"] + "/stack")
import proof_controls as pc
K, P, W = (os.environ[x] for x in "KPW")
out, jobs, crates = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:]
out.mkdir(exist_ok=True)
ALL = [c.parent.relative_to(Path(K) / "stack").as_posix() for c in sorted((Path(K) / "stack").glob("*/**/proofs")) if (c.parent / "BUILD.bazel").exists() and c.parts[len(Path(K).parts) + 1] in ("crypto", "http")]


def opened(top):
    n = 0
    for f in (top / "src").rglob("*.rt"):
        t = f.read_text()
        # not in a trait or a trait impl: there `pub` isn't allowed
        lines, depth, stop, res = t.splitlines(True), 0, None, []
        for l in lines:
            head = re.match(r"\s*(?:unsafe\s+)?(?:pub(?:\([^)]*\))?\s+)?(?:trait\b|impl\b.*\bfor\b)", l)
            if head and stop is None:
                stop = depth
            if stop is None and re.match(r"\s*(?:const\s+|unsafe\s+)*fn\s+\w", l):
                l, n = re.sub(r"^(\s*)", r"\1pub ", l, count=1), n + 1
            elif stop is None:
                l = re.sub(r"^(\s*)pub\([^)]*\)(\s+(?:const\s+|unsafe\s+)*fn\b)", r"\1pub\2", l)
            depth += l.count("{") - l.count("}")
            if stop is not None and depth <= stop and "}" in l:
                stop = None
            res.append(l)
        f.write_text("".join(res))
    return n


def every(own):
    found = list(own)
    for o in found:
        found += [x for x in pc.Crate(o).below()[0] if x not in found]
    return found


def lay(top):
    """Each crate becomes a package: a Rattle.json from its BUILD.bazel, and its root renamed to src/lib.rt, as the command wants it."""
    for crate in ALL:
        here = top / crate
        c = pc.Crate(here)
        own, library = c.below()
        told = {"path": ".", "deps": sorted(library) + [pc.Crate(o).name for o in own]}
        if "const_eval" in (here / "BUILD.bazel").read_text():
            told["const_eval"] = True
        packages = {pc.Crate(o).name: {"version": "0.1.0", "path": os.path.relpath(o, here)} for o in every(own)}
        (here / "Rattle.json").write_text(json.dumps({"name": c.name, "version": "0.1.0", "crates": {c.name: told}, "packages": packages}))
    for crate in ALL:
        c = pc.Crate(top / crate)
        for f in c.folder.glob("src/lib.rs"):
            f.unlink()
        if c.root.name != "lib.rt":
            c.root.rename(c.folder / "src/lib.rt")


def one(job):
    crate, way = job
    top = Path(W) / "s" / way
    here = top / crate
    n = opened(here) if way == "pub" else 0
    start = time.time()
    log = out / f"{crate.replace('/', '-')}.{way}"
    with open(f"{log}.jsonl", "w") as o, open(f"{log}.err", "w") as e:
        try:
            s = subprocess.run([f"{P}/cargo-rattle", "strength", "--message-format", "json"], cwd=here, stdout=o, stderr=e, timeout=3000).returncode
        except subprocess.TimeoutExpired:
            s = "timeout"
    v = [json.loads(l)["verdict"] for l in open(f"{log}.jsonl") if l.startswith("{")]
    print(crate, way, "status", s, "opened", n, {x: v.count(x) for x in ("fixed", "loose", "open")}, f"{time.time() - start:.0f}s", flush=True)


for way in ("pub",):
    if not (Path(W) / "s" / way).exists():
        shutil.copytree(K + "/stack", Path(W) / "s" / way, symlinks=True)
        lay(Path(W) / "s" / way)
with ThreadPoolExecutor(jobs) as pool:
    list(pool.map(one, [(c, w) for c in crates for w in ("pub",)]))
