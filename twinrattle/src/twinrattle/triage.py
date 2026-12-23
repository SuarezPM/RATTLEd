"""TR-T030 (TR-FR-010): whose fault a divergence is, and which documented item it may be.

Who: with a reference verdict, X breaks the tie (TR-R3), and with none, C stands alone against X. A difference that the
dialect's README lists as a choice is `semantics-choice`, which a person confirms: `known` only ranks the documents' lines
by the code words that they share with the program, rarer words counting more. Usage: python -m twinrattle.triage (KFB check)"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from functools import cache
from pathlib import Path

from .kfb import RATTLE, REF, REPO, TM, key

DOCS = {"TM": (TM, 285, 376), "REF": (REF, 64, 137), "DIALECT": (RATTLE / "tests" / "dialect" / "README.md", 71, 172)}


def attribute(C: dict, X: dict | None, R: dict | None) -> str:
    """`compiler`, `reference`, `both` or `manual`. Outcomes as in a CaseResult or a KFB meta.json."""
    def end(o):  # how it ended: aborts and panics differ in their signals, and that is no divergence
        k = key({**o, "stdout_sha256": None})
        return ("refused",) if k[0] else ("abort",) if k[1] == "panic" or k[2] == 6 else k[1:3]
    out = lambda o: o.get("stdout_sha256") or o.get("stdout_excerpt", "")
    same = lambda a, b: end(a) == end(b) and (end(a) == ("refused",) or out(a) == out(b))
    if X is None or end(X) == ("refused",):
        return "manual" if R is None or end(C) == ("refused",) else "reference" if end(R) == ("refused",) else "manual"
    if R is None:
        return "manual" if same(C, X) else "compiler"
    if same(X, C):
        return "manual" if same(R, C) else "reference"
    if same(X, R):
        return "compiler"
    return "reference" if end(C) == ("refused",) else "both"  # a refusal is no wrong answer, so R alone runs wrongly


@cache
def _lines() -> list[tuple[str, int, str, frozenset]]:
    out = []
    for doc, (path, a, b) in DOCS.items():
        for n, line in enumerate(path.read_text().splitlines()[a - 1:b], a):
            if line.startswith("- "):
                out.append((doc, n, line[2:], frozenset(w for code in re.findall(r"`([^`]+)`", line) for w in re.findall(r"[A-Za-z_]\w+", code))))
    return out


def known(src: str, top: int = 5) -> list[tuple[float, str, int, str]]:
    lines = _lines()
    seen = Counter(w for *_, ws in lines for w in ws)
    words = set(re.findall(r"[A-Za-z_]\w+", re.sub(r"//[^\n]*", "", src)))
    weight = lambda w: math.log(len(lines) / seen[w])
    scored = [(sum(map(weight, ws & words)) / math.sqrt(sum(map(weight, ws)) or 1), doc, n, text) for doc, n, text, ws in lines]
    return sorted((s for s in scored if s[0] > 0), key=lambda s: (-s[0], s[1], s[2]))[:top]


def check_kfb(root: Path | None = None) -> dict:
    """On the reproduced items whose cause the documents state: is the side right, and is the item's line among the first 5?"""
    who, found, wrong = Counter(), Counter(), []
    for f in sorted((root or REPO / "kfb" / "items").glob("*/meta.json")):
        m = json.loads(f.read_text())
        if m["status"] != "reproduced" or m["kfb_id"][4] == "N" or m["expected_detection"] not in ("C≠X", "R≠C"):
            continue
        o, truth = m["outcomes"], "reference" if m["kfb_id"][4] == "R" else "compiler"
        got = attribute(o["C"], o.get("X"), o.get("R"))
        who[got == truth] += 1
        case = next(p for p in (f.parent / "case.rs", f.parent / "case.rt") if p.exists())
        doc = "REF" if truth == "reference" else "TM"
        found[any((d, n) == (doc, m["line"]) for _, d, n, _ in known(case.read_text()))] += 1
        if got != truth:
            wrong.append((m["kfb_id"], got))
    n = sum(who.values())
    return {"items": n, "attributed": who[True], "share": round(who[True] / n, 3), "line_in_top_5": found[True], "wrong": wrong}


if __name__ == "__main__":
    print(json.dumps(check_kfb(), ensure_ascii=False))
