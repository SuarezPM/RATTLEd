"""TR-T029 (TR-FR-009): delta debugging of one divergent program, over top-level items, lines and tokens (Zeller, ddmin).

A candidate is kept only if C and X (and R, for a class that needs it) still accept it, the interpreter reports no
undefined behavior, and the class and the differing fields stay the same. A reduction is one `lab run`, not one for each
attempt. R starts from the named library (build_r.LIBRARY), which stage0 resumes from.

Usage: python -m twinrattle.reduce FILE WORK [--r]   writes WORK/min.rs"""
from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import batch, build_c, build_mir, build_r, campaign, classify, execute
from .gens.say import SAY_C, SAY_X
from .kfb import make_twin

TOKEN = re.compile(r'\s+|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'|\w+|//[^\n]*|.', re.S)


def ddmin(items: list, first: Callable[[list[list]], int | None]) -> list:
    """A 1-minimal sublist that passes: no single item of it can be left out. `first` gives the index of the first
    candidate that passes, so that it may try them at once."""
    n = 2
    while len(items) >= 2:
        size = -(-len(items) // n)
        rests = [items[:at] + items[at + size:] for at in range(0, len(items), size)]
        k = first(rests)
        if k is not None:
            items, n = rests[k], max(n - 1, 2)
        elif size == 1:
            break
        else:
            n = min(2 * n, len(items))
    return items


def blocks(src: str) -> list[str]:
    """The lines, with those that a bracket holds together as one: whole functions and types at the top level."""
    out, held = [], ""
    for line in src.splitlines(True):
        held += line
        if balanced(held):
            out.append(held)
            held = ""
    return out + [held] if held else out


def balanced(src: str) -> bool:
    """Whether every bracket is closed: most candidates fail here, before any compiler runs."""
    open_ = []
    for t in TOKEN.findall(src):
        if t in ("(", "[", "{"):
            open_.append(t)
        elif t in (")", "]", "}") and (not open_ or open_.pop() + t not in ("()", "[]", "{}")):
            return False
    return not open_


def minimize(src: str, keep: Callable[[str, int], bool], jobs: int = 1) -> str:
    """Top-level items until nothing changes, then lines, then tokens. `keep(text, worker)` is asked once for each text, by `jobs` workers."""
    if not keep(src, 0):
        raise ValueError("the program doesn't show the divergence to begin with")
    seen = {}

    def first(candidates: list[list]) -> int | None:
        texts = ["".join(c) for c in candidates]
        for at in range(0, len(texts), jobs):
            group = texts[at:at + jobs]
            new = [t for t in dict.fromkeys(group) if t not in seen]
            seen.update(zip(new, pool.map(keep, new, range(jobs))))
            for k, t in enumerate(group):
                if seen[t]:
                    return at + k
        return None

    with ThreadPoolExecutor(jobs) as pool:
        for splits in ((blocks, lambda s: s.splitlines(True)), (TOKEN.findall,)):  # lines free functions, so both again
            before = None
            while src != before:
                before = src
                for split in splits:
                    src = "".join(ddmin(split(src), first))
    return "".join(l for l in src.splitlines(True) if l.strip())


def signature(src: str, work: Path, with_r: bool) -> tuple | None:
    """(class, which of C's and the other side's fields differ), or None if a side refuses or there is no verdict."""
    work.mkdir(parents=True, exist_ok=True)
    f = work / "prog.rs"
    f.write_text(src)
    try:
        (work / "twin.rs").write_text(make_twin(src.replace(SAY_C, SAY_X)))
    except ValueError:
        return None
    if build_c.build(f, work / "c", crate="cases").returncode != 0:  # first, as the faster one
        return None
    x = subprocess.run(["rustc", "-O", "--edition", "2021", "--crate-name", "twin", "-o", str(work / "x"), str(work / "twin.rs")], capture_output=True)
    if x.returncode != 0:
        return None
    acc = lambda o: {**campaign._out(o), "accepted": True}
    C, X, R = acc(execute.run_binary(work / "c", b"")), acc(execute.run_binary(work / "x", b"")), None
    if not with_r and classify._same(C, X):
        return None  # most candidates end here, before the slower interpreter
    if with_r:
        p = work / "src" / "p0.rt"
        p.parent.mkdir(exist_ok=True)
        p.write_text("#![dialect(Rust)]\n" + src)
        batch.generate([p], work / "helpers", work)
        w = work / "stage0"
        subprocess.run(["rm", "-rf", str(w)])
        res = build_r.build(work, w, jobs=8, job_memory=4)
        if res["rc"] != 0 or res["skipped_cases"]:
            return None
        R = acc(execute.run_binary(work / "program_r", batch.selector(0), timeout=120))
    I = campaign._interp(build_mir.library(work.parent), work / "prog.mir", work, f)
    cls, _ = classify.classify(R, C, I, X, skipped=not with_r)
    if not cls.startswith("TR-D"):
        return None
    other = {"TR-D0": I[0], "TR-D6": X}.get(cls, R)
    return cls, tuple(k for k in ("stdout_sha256", "status", "signal", "timeout") if C.get(k) != other.get(k))


def reduce(src: str, work: Path, with_r: bool = False, jobs: int = 4) -> tuple[str, tuple]:
    if not with_r:  # C has `println!` too, and the long helper is for stage0 only
        src = src.replace(SAY_C, SAY_X)
    want = signature(src, work / "try0", with_r)
    if want is None:
        raise ValueError("no divergence in the program")
    keep = lambda s, k: balanced(s) and signature(s, work / f"try{k}", with_r) == want
    return minimize(src, keep, 1 if with_r else jobs), want


if __name__ == "__main__":
    out = Path(sys.argv[2])
    text, sig = reduce(Path(sys.argv[1]).read_text(), out, "--r" in sys.argv)
    (out / "min.rs").write_text(text)
    print(f"{sig}: {len(Path(sys.argv[1]).read_text().splitlines())} → {len(text.splitlines())} lines\n{text}")
