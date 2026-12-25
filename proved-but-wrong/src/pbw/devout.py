"""Parse `bazel run //X:NAME.dev` output (PB-FR-004/007). Formats are taken from real fixtures in tests/fixtures/dev
(Art. IX): errors as `error: MSG\n  --> FILE:LINE:COL`, unanswered goals as `goal NAME, line N : STATEMENT`."""
from __future__ import annotations

import re

NOISE = re.compile(r"Read-only file system|^\[\d+ / \d+\]|^(INFO|Loading|Analyzing|Computing|WARNING|DEBUG)|currently loading|Extracting|Starting local|Invocation ID")
ERR = re.compile(r"^error: (.*)$")
LOC = re.compile(r"^\s*--> (\S+):(\d+):(\d+)")
GOAL = re.compile(r"^\s*goal (\S+), line (\d+) : (.*)$")
FUNC = re.compile(r"^error: `([^`]+)` has goals that (?:proofs/ doesn't answer|its tactic doesn't prove)")
MISSING = re.compile(r"missing field\(s\) of `([^`]+)`: (.*)$")


def clean(text: str) -> list[str]:
    return [l for l in text.splitlines() if l.strip() and not NOISE.search(l)]


def parse(text: str) -> dict:
    lines = clean(text)
    errors, goals = [], []
    i = 0
    passed = any("passes its trial" in l for l in lines)
    while i < len(lines):
        m = ERR.match(lines[i])
        if not m:
            i += 1
            continue
        msg = m.group(1)
        file = line = None
        if i + 1 < len(lines) and LOC.match(lines[i + 1]):
            lm = LOC.match(lines[i + 1])
            file, line = lm.group(1), int(lm.group(2))
        fm = FUNC.match(lines[i])
        block = []
        j = i + 1
        while j < len(lines) and not ERR.match(lines[j]) and not lines[j].startswith("found "):
            block.append(lines[j])
            j += 1
        if fm:
            facts, paste, in_paste = [], [], False
            for b in block:
                g = GOAL.match(b)
                if g:
                    goals.append({"function": fm.group(1), "name": g.group(1), "line": int(g.group(2)), "statement": g.group(3)})
                elif "answer each goal in proofs/" in b:
                    in_paste = True
                elif in_paste:
                    paste.append(b[6:] if b.startswith("      ") else b.strip())
                elif not LOC.match(b) and not b.strip().startswith(("|", "to have the default", "pub from Rattle.core.specs.Lemmas.Auto", "or answer")) and not re.match(r"^\s*\d+ \|", b):
                    facts.append(b.strip())
            for g in goals:
                if g["function"] == fm.group(1):
                    g["facts"] = facts
                    g["paste_text"] = "\n".join(paste)
        mm = MISSING.search(msg)
        errors.append({"file": file, "line": line, "message": msg, "missing_fields": [x.strip() for x in mm.group(2).split(",")] if mm else [],
                       "record": mm.group(1) if mm else None, "function": fm.group(1) if fm else None})
        i = j
    return {"passed": passed, "open_goals": goals, "errors": errors}


def judged(r: dict) -> bool:
    """Whether the prover answered at all: it passed, left a goal open, or refused a text in proofs/. An error in the program itself
    (a type, a missing arm), or a function that `.dev` doesn't know, says nothing of the contract."""
    return r["passed"] or bool(r["open_goals"]) or any(e.get("function") or e.get("record") or "proofs/" in (e.get("file") or "") for e in r["errors"])
