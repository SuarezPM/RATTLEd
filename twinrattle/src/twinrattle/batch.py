"""Batching (TR-FR-001): many cases become modules of one crate whose `main` reads a selector byte from stdin.
Port of rattle/rattle/reference/tests/run.sh (module rewrite rules, helpers install, dispatcher, crates file)."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

LIBRARY_ORDER = ["core", "os", "access", "heap", "global", "alloc", "std"]


def rewrite(src: str, i: int) -> str:
    # sed -E "s/^fn main/pub fn main/; s/\bcrate::/&case$i::/g; s/pub\(crate\)/pub(in crate::case$i)/g"
    out = []
    for line in src.split("\n"):
        line = re.sub(r"^fn main", "pub fn main", line)
        line = re.sub(r"\bcrate::", f"crate::case{i}::", line)
        line = line.replace("pub(crate)", f"pub(in crate::case{i})")
        out.append(line)
    return "\n".join(out)


def generate(programs: list[Path], helpers: Path, out: Path) -> Path:
    """Write out/cases/{caseN.rt, caseN/<helper>.rt, main.rt}; at most 256 cases (one selector byte, 255 = none)."""
    if len(programs) > 255:
        raise ValueError("a batch holds at most 255 cases")
    cases = out / "cases"
    if cases.exists():
        shutil.rmtree(cases)
    cases.mkdir(parents=True)
    lines = []
    for i, p in enumerate(programs):
        src = Path(p).read_text()
        (cases / f"case{i}.rt").write_text(rewrite(src, i))
        for helper in re.findall(r"(?m)^mod (\w+);", src):
            dst = cases / f"case{i}" / f"{helper}.rt"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(helpers / f"{helper}.rt", dst)
        lines.append(f"mod case{i};")
    lines.append("fn main() -> u8 { let mut it = [255u8]; let _ = std::io::read(0, &mut it); match it[0] {")
    lines += [f"{i} => case{i}::main()," for i in range(len(programs))]
    lines.append("_ => 255 } }")
    (cases / "main.rt").write_text("\n".join(lines) + "\n")
    return cases / "main.rt"


def crates_file(library: Path, declared: Path, out: Path) -> Path:
    rows, earlier = [], ""
    for c in LIBRARY_ORDER:
        rows.append(f"{c} {library / c / 'src' / 'lib.rt'}{earlier}")
        earlier += f" {c}"
    rows.append(f"declared {declared} std")
    rows.append("cases cases/main.rt os std declared")
    p = out / "crates"
    p.write_text("\n".join(rows) + "\n")
    return p


def selector(i: int) -> bytes:
    return bytes([i])
