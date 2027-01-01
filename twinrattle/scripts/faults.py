#!/usr/bin/env python3
"""Asks any Rattle compiler about the documented faults of its front end: 67 small programs, each built with it and with rustc.

    python3 scripts/faults.py RATTLE [--library DIR] [--out FILE.json] [--before FILE.json] [--jobs N] [--only ID…]

RATTLE is the compiler's program. DIR has the built library, as `core.rti` or `core/core.rti` with the files beside it; without it,
the folders around RATTLE are searched. Needs Python 3.11 and `rustc`, and nothing else of this repository. The programs don't touch
files or the network, but some have undefined behaviour on purpose, and the compiler may be anybody's: run it in a sandbox.

A fault "shows" if the program ends otherwise than rustc's, or only one of the two compilers takes it, in the way that the item says.
What the command says of each item, and of `--before`, an earlier result:

  shows      the documented fault is there
  as rustc   both do the same
  refused    the compiler refuses what rustc takes: no wrong program is built, but it isn't what Rust does. In KFB-008 the fault
             is itself a refusal: it shows if the error is the first release's, and with another error it counts as refused
  otherwise  the two differ, but not in the way that the item says: read it

It ends with 1 if a fault shows that --before says didn't, and with an error if a compiler hangs or breaks down, or can't even
build an empty program: that is no refusal, and says nothing of the faults."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import signal
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ITEMS = Path(__file__).resolve().parents[1] / "kfb" / "items"
OF_THE_COMPILER = ("C≠X", "C-refuses", "X-refuses")
CRATES = ["core", "os", "access", "heap", "global", "alloc", "std"]  # in the order of their dependencies
BUILD, RUN = 600, 60  # seconds


def library(rattle: Path, given: Path | None) -> dict[str, Path]:
    """The built crates of the library. A folder counts if it has each crate's `.rti`, and `.rts` beside it, which linking needs."""
    def crates(d: Path) -> dict[str, Path] | None:
        for form in ("{0}.rti", "{0}/{0}.rti"):
            found = {c: d / form.format(c) for c in CRATES}
            if all(p.is_file() and p.with_suffix(".rts").is_file() for p in found.values()):
                return found
        return None

    if given:
        if not (found := crates(given)):
            sys.exit(f"{given} doesn't have the library: {CRATES[0]}.rti and .rts, and so on for {', '.join(CRATES[1:])}")
        return found
    for up in list(rattle.parents)[:3]:
        for core in sorted(up.rglob("core.rti")):
            for d in (core.parent, core.parent.parent):
                if found := crates(d):
                    return found
    sys.exit(f"no built library around {rattle}: name its folder with --library")


def twin(src: str) -> str:
    """The same program for rustc: `fn main() -> u8` becomes a function whose result is the exit status, and `Drop` isn't derived."""
    if "fn main() -> u8" not in src:
        raise ValueError("a program without a twin of its own needs `fn main() -> u8`")
    src = re.sub(r"(?m)^\s*#\[derive\(Drop\)\]\n", "", src)
    src = re.sub(r"#\[derive\(([^)]*)\)\]", lambda m: "#[derive(" + ", ".join(t for t in (x.strip() for x in m[1].split(",")) if t != "Drop") + ")]", src)
    return src.replace("fn main() -> u8", "fn rattle_main() -> u8", 1) + "\nfn main() {\n    std::process::exit(rattle_main() as i32);\n}\n"


def call(argv: list, limit: int, cwd: Path, stdin: bytes = b"") -> tuple[int | None, bytes, str]:
    try:
        p = subprocess.run([str(a) for a in argv], cwd=cwd, input=stdin, capture_output=True, timeout=limit)
    except subprocess.TimeoutExpired:
        return None, b"", "the time ran out"
    lines = p.stderr.decode("utf-8", "replace").strip().splitlines()
    return p.returncode, p.stdout, next((l for l in lines if "error" in l), lines[0] if lines else "")[:300]


class NoAnswer(Exception):
    """A compiler that hangs or breaks down has not refused the program."""


def build(who: str, argv: list, cwd: Path) -> str | None:
    """None if it was built, or the error of a refusal: both compilers then end with 1 and say `error`."""
    status, _, err = call(argv, BUILD, cwd)
    if status == 0:
        return None
    if status == 1 and "error" in err and "compiler bug" not in err:
        return err
    raise NoAnswer(f"{who} gave no answer: status {status}, {err or 'no message'}")


def ending(status: int | None, out: bytes) -> dict:
    """A panic is the signal SIGILL in Rattle and the status 101 in rustc. What was printed counts only if the program ended by itself."""
    if status is None:
        return {"ends": "hangs"}
    if status in (-signal.SIGILL, 101):
        return {"ends": "panics"}
    return {"ends": f"signal {-status}" if status < 0 else f"status {status}", "output": hashlib.sha256(out).hexdigest()[:16], "text": out[:200].decode("utf-8", "replace")}


def first_error(meta: dict) -> str | None:
    """The error of the first release, if it refused the item's program."""
    return meta["outcomes"]["C"].get("refused")


def judge(expected: str, c: dict, x: dict, first: str | None) -> tuple[str | None, str]:
    """How the compiler (C) and rustc (X) differ, and the word for it. A refusal with another error than `first` isn't the documented fault."""
    if "refused" in c or "refused" in x:
        how = None if "refused" in c and "refused" in x else "C-refuses" if "refused" in c else "X-refuses"
    else:
        how = None if (c["ends"], c.get("output")) == (x["ends"], x.get("output")) else "C≠X"
    same = how == expected and (how != "C-refuses" or c["refused"] == first)
    return how, "shows" if same else "as rustc" if how is None else "refused" if how == "C-refuses" else "otherwise"


def with_rattle(rattle: Path, lib: dict[str, Path], src: Path, dep: Path | None, edition: str | None, w: Path, stdin: bytes = b"") -> dict:
    below = ",".join(CRATES)
    roots = [",".join([f"{c}={lib[c]}", *CRATES[:i]]) for i, c in enumerate(CRATES)] + ([f"dep={dep},{below}"] if dep else [])
    err = build("the compiler", [rattle, "build", "--unproved", "--crate-name", "kfb", "--output", w / "c", "--library-crates", below,
                                 *(["--edition", f"kfb/{edition}"] if edition else []), *roots, f"kfb={src},{'dep,' if dep else ''}{below}"], w)
    return {"refused": err} if err else ending(*call([w / "c"], RUN, w, stdin)[:2])


def with_rustc(src: Path, dep: Path | None, edition: str | None, w: Path, stdin: bytes = b"") -> dict:
    if dep and (err := build("rustc", ["rustc", "-O", "--edition", "2024", "--crate-type", "lib", "--crate-name", "dep", "-o", w / "libdep.rlib", dep], w)):
        raise NoAnswer(f"rustc refuses {dep}: {err}")
    err = build("rustc", ["rustc", *(["--extern", f"dep={w / 'libdep.rlib'}"] if dep else []), "-O", "-C", "overflow-checks=on", "--edition", edition or "2024",
                          "--crate-name", "twin", "-o", w / "x", src], w)
    return {"refused": err} if err else ending(*call([w / "x"], RUN, w, stdin)[:2])


def check(rattle: Path, lib: dict[str, Path]) -> None:
    """Each compiler has to build an empty program. One that has no library or no linker refuses all, and that is no answer."""
    with tempfile.TemporaryDirectory(prefix="fault-") as t:
        w = Path(t)
        (w / "empty.rs").write_text("fn main() {}\n", encoding="utf-8")
        for who, end in (("the compiler", with_rattle(rattle, lib, w / "empty.rs", None, None, w)), ("rustc", with_rustc(w / "empty.rs", None, None, w))):
            if end.get("ends") != "status 0":
                raise NoAnswer(f"{who} can't build and run an empty program: {end.get('refused') or end['ends']}")


def ask(item: Path, rattle: Path, lib: dict[str, Path]) -> dict | None:
    """One item, or None if it isn't about the compiler."""
    meta = json.loads((item / "meta.json").read_text(encoding="utf-8"))
    src = next((p for p in (item / "case.rt", item / "case.rs") if p.is_file()), None)
    if meta.get("expected_detection") not in OF_THE_COMPILER or src is None:
        return None
    edition, dep = meta.get("edition"), item / "dep.rs" if (item / "dep.rs").is_file() else None
    stdin = (item / "stdin").read_bytes() if (item / "stdin").is_file() else b""
    with tempfile.TemporaryDirectory(prefix="fault-") as t:
        w = Path(t)
        rs = item / "case.twin.rs"
        if not rs.is_file():
            rs = w / "twin.rs"
            rs.write_text(twin(src.read_text(encoding="utf-8")), encoding="utf-8")
        try:
            c, x = with_rattle(rattle, lib, src, dep, edition, w, stdin), with_rustc(rs, dep, edition, w, stdin)
        except NoAnswer as why:
            raise NoAnswer(f"{meta['kfb_id']}: {why}") from None
    how, word = judge(meta["expected_detection"], c, x, first_error(meta))
    return {"id": meta["kfb_id"], "answer": word, "expected": meta["expected_detection"], "found": how, "first_release": "shows" if meta["status"] == "reproduced" else "doesn't",
            "compiler": c, "rustc": x, "says": meta["quote"], "line": meta["line"]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rattle", type=Path)
    ap.add_argument("--library", type=Path)
    ap.add_argument("--items", type=Path, default=ITEMS)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--before", type=Path)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    rattle = a.rattle.resolve()
    lib = library(rattle, a.library and a.library.resolve())
    dirs = [d for d in sorted(a.items.iterdir()) if (d / "meta.json").is_file() and (not a.only or d.name in a.only)]
    try:
        check(rattle, lib)
        with ThreadPoolExecutor(a.jobs) as pool:
            rows = [r for r in pool.map(lambda d: ask(d, rattle, lib), dirs) if r]
    except NoAnswer as why:
        sys.exit(str(why))
    if not rows:
        sys.exit("no item to ask")
    before = {r["id"]: r["answer"] for r in json.loads(a.before.read_text(encoding="utf-8"))["items"]} if a.before else {}
    print("| Item | First release | Now |" + (" Before |" if before else "") + " What Rattle's documents say |\n|---|---|---|" + ("---|" if before else "") + "---|")
    for r in rows:
        says = r["says"].replace("|", "\\|").replace("\n", " ")
        print(f"| {r['id']} | {r['first_release']} | {r['answer']} |" + (f" {before.get(r['id'], '')} |" if before else "") + f" {says[:110]}{'…' if len(says) > 110 else ''} |")
    count = Counter(r["answer"] for r in rows)
    print(f"\n{len(rows)} items: " + ", ".join(f"{n} {w}" for w, n in count.most_common()) + f". In the first release, {sum(r['first_release'] == 'shows' for r in rows)} showed.")
    if a.out:
        sha = hashlib.sha256(rattle.read_bytes()).hexdigest()
        a.out.write_text(json.dumps({"compiler_sha256": sha, "rustc": call(["rustc", "--version"], 60, Path.cwd())[1].decode().strip(), "count": count, "items": rows}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    worse = [r["id"] for r in rows if r["answer"] == "shows" and before.get(r["id"], "shows") != "shows"]
    if worse:
        print("Shows again: " + ", ".join(worse))
    return bool(worse)


if __name__ == "__main__":
    raise SystemExit(main())
