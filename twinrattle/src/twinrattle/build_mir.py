"""Oracle I inputs (TR-FR-002/003): per-crate MIR via `rattle mir`, using the library's Bazel-built interfaces.

Facts (verified 2026-12-20, D-TR-03): `rattle mir` takes one crate (ROOT) plus `--interface`/`--codegen-interface` of every
crate below; the whole-program tar form belongs to `cli/listing`, not `rattle`. `rattle interpret` needs the MIR of
every crate, and does not connect stdin (a read gets EOF), so each case gets its own `cases<i>.mir` whose `main`
has the selector built in.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

RATTLE_DIR = Path(__file__).resolve().parents[4] / "rattle" / "rattle"
RATTLE = RATTLE_DIR / "build" / "rattle"
LIBS = ["core", "os", "access", "heap", "global", "alloc", "std"]
LC = ["--library-crates", ",".join(LIBS)]
SELECTOR = "let mut it = [255u8]; let _ = std::io::read(0, &mut it);"


def iface(crates: list[str]) -> list[str]:
    b = RATTLE_DIR / "bazel-bin" / "library"
    out = []
    for c in crates:
        out += ["--interface", str(b / c / f"{c}.rti"), "--codegen-interface", str(b / c / f"{c}.rtc")]
    return out


def mir(crate: str, root: Path, out: Path, below: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([str(RATTLE), "mir", "--crate-name", crate, "--output", str(out), *LC, *iface(below), str(root)],
                          capture_output=True, text=True)


def library(work: Path) -> list[Path]:
    paths = []
    for i, c in enumerate(LIBS):
        p = work / f"{c}.mir"
        if not p.exists():
            r = mir(c, RATTLE_DIR / "library" / c / "src" / "lib.rt", p, LIBS[:i])
            if r.returncode != 0:
                raise RuntimeError(r.stderr[:500])
        paths.append(p)
    return paths


def per_case(work: Path, n: int) -> list[tuple[int, Path, str]]:
    """Returns (i, mir path or None, compiler stderr) for each case."""
    main = work / "cases" / "main.rt"
    orig = main.read_text()
    assert SELECTOR in orig
    out = []
    try:
        for i in range(n):
            main.write_text(orig.replace(SELECTOR, f"let it = [{i}u8];"))
            p = work / f"cases{i}.mir"
            r = mir("cases", main, p, LIBS)
            out.append((i, p if r.returncode == 0 else None, r.stderr))
    finally:
        main.write_text(orig)
    return out


def interpret(libs: list[Path], case_mir: Path, out: Path, seed: int = 0, timeout: float = 300) -> dict:
    try:
        r = subprocess.run([str(RATTLE), "interpret", "--crate-name", "cases", "--output", str(out), "--seed", str(seed),
                            *map(str, libs), str(case_mir)], capture_output=True, timeout=timeout)
        ended = out.read_text().strip() if out.exists() else ""
        return {"rc": r.returncode, "stdout": r.stdout, "stderr": r.stderr.decode("utf-8", "replace"), "ended": ended}
    except subprocess.TimeoutExpired:
        return {"rc": None, "stdout": b"", "stderr": "", "ended": "timeout"}
