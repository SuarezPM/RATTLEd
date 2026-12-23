"""TR-T040 (RQ6): does ghost code change what runs? Each program is built twice by C: as it is, and with its ghost code taken out.

`strip` takes out clauses, `ghost` blocks, fields, members and parameters, `prove!` and the marks `#[total]`, `#[never_panics]` and
`#[partial]`. `#[unconfined]` stays: on `main` it is no ghost code, but chooses another entry, which buffers standard output. Lines and
the folder stay the same, since panic messages have them. Both copies are built with no proofs, by the steps of community_run.
The comparison is of the machine code: if two executables are the same bytes, no input can tell them apart. If they differ, both are run
and their output is compared. A library's object file also has a fingerprint of its interface, so for a library `same-code` says more
than a program needs, and `other-code` may be only that; its code counts through the programs that link it.
All code is untrusted here: every step is in bwrap, as in community_run. The stripped copies are disposable and never published.

Usage: python -m twinrattle.ghost WORK [ID-SUBSTRING]"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pbw import rtscan
from rattle_lab import corpus

from . import campaign, community, execute
from .build_mir import RATTLE_DIR
from .community_run import LC, LIBS, LIBRARY, Build, Refused, order, root_file, targets

OFFICIAL = RATTLE_DIR / "tests" / "programs"


def strip(src: str) -> str:
    toks = rtscan.tokenize(src)
    gone: list[tuple[int, int]] = []
    text = lambda k: toks[k].text if k < len(toks) else ""
    close = lambda k: rtscan._match(toks, k, "{", "}")
    i = 0
    while i < len(toks):
        t, last = toks[i], None
        if t.kind == "attr" and set(rtscan._mark_names(t.text)) - {"unconfined"}:
            last = i
        elif t.kind == "ident" and t.text == "ghost":
            if text(i + 1) == "{":
                last = close(i + 1)
            elif i + 1 < len(toks) and toks[i + 1].kind == "ident" and text(i + 2) in (":", "=") and text(i + 3) == "{":
                last = close(i + 3)
                if text(last + 1) == "=" and text(last + 2) == "{":
                    last = close(last + 2)
            if last is not None and text(last + 1) in (";", ","):
                last += 1
        elif t.kind == "ident" and t.text == "prove" and text(i + 1) == "!" and text(i + 2) == "{":
            last = close(i + 2)
            last += text(last + 1) == ";"
        elif t.kind == "ident" and t.text in rtscan.CLAUSE_KEYWORDS and rtscan._is_clause_start(toks, i):
            k = i + 1
            while text(k) != "{":
                k += 1
            last = close(k)
        if last is None:
            i += 1
        else:
            first = i
            if t.text == "ghost":  # with its `pub` or `pub(crate)`
                if text(i - 1) == ")" and text(i - 3) == "(" and i >= 4 and text(i - 4) == "pub":
                    first = i - 4
                elif i and text(i - 1) == "pub":
                    first = i - 1
            gone.append((toks[first].pos, toks[last].end))
            i = last + 1
    out, at = [], 0
    for a, b in gone:
        out.append(src[at:a] + "\n" * src.count("\n", a, b))
        at = b
    return "".join(out) + src[at:]


def large(folder: str, names: list[str]) -> list[str]:
    """What a crate's code doesn't need: the corpus has 14 GB, nearly all of it history, builds and data."""
    return [n for n in names if n in (".git", "node_modules", "target", ".bazel") or n.startswith("bazel-")
            or ((p := Path(folder) / n).is_file() and p.stat().st_size > 2_000_000)]


def copy(checkout: Path, to: Path, links: bool) -> None:
    """`links` keeps symbolic links as they are: a stranger's may point anywhere. Those of the official programs point to other tests."""
    if to.exists():
        shutil.rmtree(to)
    shutil.copytree(checkout, to, symlinks=links, ignore=large, ignore_dangling_symlinks=True)


def strip_all(root: Path) -> list[Path]:
    """Takes the ghost code out of a copy, in place. Returns the files that changed."""
    changed = []
    for f in root.rglob("*.rt"):
        if f.is_file() and not f.is_symlink():
            old = f.read_text(errors="surrogateescape")
            if (new := strip(old)) != old:
                f.write_text(new, errors="surrogateescape")
                changed.append(f)
    return changed


def runs(a: bytes, b: bytes) -> list[int]:
    """The lengths of the runs of bytes in which two files of one size differ, or [-1] for two sizes. Two runs with fewer than 8 equal bytes between them are one."""
    if len(a) != len(b):
        return [-1]
    out: list[list[int]] = []
    for i in (i for i, (x, y) in enumerate(zip(a, b)) if x != y):
        if out and i - out[-1][1] < 8:
            out[-1][1] = i
        else:
            out.append([i, i])
    return [y - x + 1 for x, y in out]


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def official() -> dict[str, dict]:
    """The official programs, with labels as if tests/programs were a repository of its own."""
    ts = {l: t for l, t in targets(OFFICIAL).items() if t["name"].isidentifier()}  # `x.v3` is x again for another processor
    for t in ts.values():
        if t["rule"] == "program_test" and not t["root"]:
            t["root"] = "src/main.rt"
        t["deps"] = ["//" + d.removeprefix("//tests/programs/") for d in t["deps"] if not d.startswith("//library/")]
    return ts


def make(checkout: Path, ts: dict, label: str, work: Path) -> dict[str, str]:
    """The digest of each crate's machine code, and of the executable for a program."""
    b, out = Build(checkout, work), {}
    crates = order(ts, label)
    if outside := sorted({d for l in crates for d in ts[l]["outside"]}):
        raise Refused("needs " + ", ".join(outside))
    program = ts[label]["rule"] in ("rattle_binary", "program_test")
    names: list[str] = []
    for l in crates[:-1] if program else crates:
        b.crate(ts[l], names, tests=False)
        names.append(ts[l]["name"])
        out[ts[l]["name"]] = digest(work / f"{names[-1]}.rts")
    if program:
        n = ts[label]["name"]
        opts = ["--edition", f"{n}/{ts[label]['edition']}"] if ts[label]["edition"] else []
        b.must("bodies", "--crate-name", n, *LC, *b.below(names), *opts, "--output", f"/work/{n}.rtb", "--export-output", f"/work/{n}.rtg", root_file(ts[label]))
        b.must("object", "--crate-name", n, *LC, "--output", f"/work/{n}.rts", f"/work/{n}.rtb", *b.exports(names))
        b.must("link", "--crate-name", n, "--unproved", "--output", f"/work/{n}.exe", *[str(LIBRARY / x / f"{x}.rts") for x in LIBS], *[f"/work/{x}.rts" for x in names], f"/work/{n}.rts")
        out["executable"] = digest(work / f"{n}.exe")
    return out


def attempt(src: Path, ts: dict, label: str, work: Path) -> dict[str, str] | str:
    """`make`, or why it was refused."""
    try:
        return make(src, ts, label, work)
    except (Refused, KeyError, subprocess.TimeoutExpired) as e:
        return (str(e) or repr(e))[:300]


def compare(row: dict, name: str, a: dict | str, b: dict | str, here: Path) -> dict:
    if isinstance(a, str):
        return row | {"result": "not-built", "why": a}
    if isinstance(b, str):
        return row | {"result": "stripped-refused", "why": b}
    row = row | {"crates": len(a)}
    if a == b or ("executable" in a and a["executable"] == b["executable"]):
        return row | {"result": "same-code"}
    row["changed"] = sorted(k for k in a if a[k] != b.get(k))
    if "executable" not in a:
        return row | {"result": "other-code", "runs": {k: runs(*((here / d / f"{k}.rts").read_bytes() for d in ("with", "without"))) for k in row["changed"]}}
    x, y = (campaign._out(execute.run_binary(here / d / f"{name}.exe", b"")) for d in ("with", "without"))
    return row | {"result": "same-run" if x == y else "differs", "with": x, "without": y}


def main(argv: list[str]) -> int:
    work = Path(argv[0]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    jobs = [("official", OFFICIAL, official())]
    entries = {j["id"]: j for j in map(json.loads, (community.CORPUS / "manifest.v1.jsonl").read_text().splitlines())}
    jobs += [(k, corpus.checkout(e), None) for k, e in entries.items()]
    out = community.DATA / "ghost.v1.jsonl" if len(argv) < 2 else work / "ghost.jsonl"
    count: dict[str, int] = {}
    with ThreadPoolExecutor(3) as pool, out.open("w") as fh:
        for ident, checkout, ts in jobs:
            if len(argv) > 1 and argv[1] not in ident:
                continue
            src, builds = work / "src" / re.sub(r"\W+", "_", ident), work / "build" / re.sub(r"\W+", "_", ident)
            copy(checkout, src, ident != "official")
            ts = {l: {**t, "dir": src / t["dir"].relative_to(checkout)} for l, t in (ts or targets(checkout)).items()}
            if ident != "official" and any(l.endswith("library/std:std") for l in ts):
                print(ident, "is a copy of Rattle's repository", flush=True)
                shutil.rmtree(src)
                continue
            labels = sorted(l for l, t in ts.items() if t["rule"] in ("rattle_binary", "rattle_library", "program_test"))
            here = {l: builds / re.sub(r"\W+", "_", l) for l in labels}
            first = list(pool.map(lambda l: attempt(src, ts, l, here[l] / "with"), labels))
            changed = strip_all(src)
            second = list(pool.map(lambda l: attempt(src, ts, l, here[l] / "without"), labels))
            for l, a, b in zip(labels, first, second):
                ghost = 0 if isinstance(a, str) else sum(any(f.is_relative_to(ts[c]["dir"]) for c in order(ts, l)) for f in changed)
                r = compare({"entry": ident, "target": l, "rule": ts[l]["rule"], "ghost_files": ghost}, ts[l]["name"], a, b, here[l])
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                fh.flush()
                count[r["result"]] = count.get(r["result"], 0) + 1
                if r["result"] != "same-code":
                    print(ident, l, r["result"], str(r.get("why", r.get("changed", "")))[:200], flush=True)
            print(ident, len(changed), "files with ghost code,", len(labels), "targets", count, flush=True)
            if ident != "official":
                shutil.rmtree(src)
                shutil.rmtree(builds, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
