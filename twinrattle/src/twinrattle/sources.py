"""Program sources for campaigns (TR-FR-007): official rattle tests and reference tests, statically filtered."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

RATTLE = Path(__file__).resolve().parents[4] / "rattle" / "rattle"
OFFICIAL = ["tests/language", "tests/dialect", "tests/programs", "tests/first_programs", "reference/tests/programs"]
IO_RX = re.compile(r"\b(io::(read|open|stdin|args|env)|std::env|fs::|File::|net::|args\(\)|thread::|spawn|time::|Instant|SystemTime|rand|getrandom)\b")
FFI_RX = re.compile(r'extern\s+"C"|#\[link|\basm!|\basm\s+fn')
MAIN_RX = re.compile(r"(?m)^\s*(pub\s+)?(async\s+)?fn\s+main\s*\(")


def reasons(text: str) -> list[str]:
    r = []
    if not MAIN_RX.search(text):
        r.append("no-main")
    if IO_RX.search(text):
        r.append("io-beyond-stdout")
    if FFI_RX.search(text):
        r.append("ffi")
    if re.search(r"\bunconfined\b|#\[test\]", text) and not MAIN_RX.search(text):
        r.append("test-only")
    return r


def scan(root: Path = RATTLE) -> dict:
    report = {}
    for folder in OFFICIAL:
        base = root / folder
        files = sorted(p for p in base.rglob("*") if p.suffix in (".rt", ".rs") and p.is_file())
        kept, why = [], Counter()
        for f in files:
            rs = reasons(f.read_text(errors="replace"))
            if rs:
                why.update(rs)
            else:
                kept.append(str(f.relative_to(root)))
        report[folder] = {"files": len(files), "kept": len(kept), "excluded": dict(why), "kept_paths": kept}
    return report


def official() -> list[str]:
    """The kept official programs, in a fixed order. reference/tests/programs has its own full run (TR-T012)."""
    return [p for folder, v in sorted(scan().items()) if folder.startswith("tests/") for p in v["kept_paths"]]


def write_report(out: Path) -> dict:
    r = scan()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(r, indent=1))
    return r
