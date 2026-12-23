"""Claims: lint untiered words (Art. II) and verify claims resolve to evidence (Art. X)."""
import json
import re
from pathlib import Path

from . import ledger, schema

WORDS = re.compile(r"\b(verified|proved|proven|safe|correct|guaranteed?)\b", re.I)
TIER = re.compile(r"\b(PROVED|TESTED|TRUSTED)\b|\\tier\{|\[tier:", re.I)
OK_CONTEXT = re.compile(r"(proved\s*=\s*False|`[^`]*(verified|proved)[^`]*`|build_status|\"proved\"|unproved|not (verified|proved))", re.I)


def lint_text(text: str, name: str = "<text>") -> list[str]:
    out = []
    in_fence = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or line.lstrip().startswith(("%", "#!")):
            continue
        scrub = OK_CONTEXT.sub("", line)
        if WORDS.search(scrub) and not TIER.search(line):
            out.append(f"{name}:{n}: untiered claim word: {WORDS.search(scrub).group(0)!r}")
    return out


def lint(paths: list[Path]) -> list[str]:
    out = []
    for p in paths:
        files = [p] if p.is_file() else [*p.glob("README.md"), *p.glob("paper/*.tex"), *p.glob("drafts/*.md")]
        for f in files:
            out += lint_text(f.read_text(encoding="utf-8", errors="replace"), str(f))
    return out


def verify(repo: Path, ledger_dir=None) -> list[str]:
    problems = []
    cf = repo / "paper" / "claims.jsonl"
    if not cf.exists():
        return [f"{cf} missing"]
    runs = {r["run_id"] for r in ledger.find(lambda r: True, ledger_dir=ledger_dir)}
    for n, line in enumerate(cf.read_text().splitlines(), 1):
        if not line.strip():
            continue
        c = json.loads(line)
        for e in schema.errors("claim", c):
            problems.append(f"claims.jsonl:{n}: {e}")
        if c.get("status") == "supported":
            for rid in c.get("evidence", {}).get("run_ids", []):
                if rid not in runs:
                    problems.append(f"{c['claim_id']}: unknown run {rid}")
            for df in c.get("evidence", {}).get("data_files", []):
                if not (repo / df).exists():
                    problems.append(f"{c['claim_id']}: missing data file {df}")
    for tex in (repo / "paper").glob("*.tex"):
        t = tex.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"\\input\{([^}]+)\}", t):
            target = m.group(1)
            if "figures/" not in target:
                problems.append(f"{tex.name}: \\input{{{target}}} not from figures/")
            elif not ((repo / "paper" / target).exists() or (repo / target.lstrip("./")).exists()
                      or (repo / (target + ".tex")).exists() or (repo / "paper" / (target + ".tex")).exists()):
                problems.append(f"{tex.name}: \\input{{{target}}} missing (run figures/Makefile)")
        for m in re.finditer(r"\\num\{([^}]+)\}", t):
            problems.append(f"{tex.name}: hand-typed \\num{{{m.group(1)}}}; use \\input from figures/")
    return problems
