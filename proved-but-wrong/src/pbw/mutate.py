"""Implementation mutants (PB-FR-006, research.md PB-R6): AOR, ROR, CRP, COR, RVR, SDL.

Rewrites are textual, on the token stream of function bodies only (never inside clause spans), so a
surviving mutant means the contract does not pin the behavior that changed. Selection is seeded.
"""
from __future__ import annotations

import difflib
import hashlib
import random
import re
from dataclasses import dataclass

from . import rtscan

DEFAULTS = [(re.compile(r"^(u8|u16|u32|u64|u128|usize|i8|i16|i32|i64|i128|isize)$"), "0"), (re.compile(r"^bool$"), "false"),
            (re.compile(r"^Option<"), "None"), (re.compile(r"^Vec<"), "Vec::new()")]
AOR = {"+": "-", "-": "+", "*": "/", "/": "*", "%": "/"}
ROR = {"<": "<=", "<=": "<", ">": ">=", ">=": ">", "==": "!=", "!=": "=="}


@dataclass
class Mutant:
    mutant_id: str
    op: str
    file: str
    item_path: str
    line: int
    start: int          # byte offsets in the original source
    end: int
    original: str
    replacement: str

    def apply(self, src: str) -> str:
        return src[:self.start] + self.replacement + src[self.end:]

    def diff(self, src: str) -> str:
        new = self.apply(src)
        return "".join(difflib.unified_diff(src.splitlines(True), new.splitlines(True), f"a/{self.file}", f"b/{self.file}", n=1))


def _adj(toks, i, text):
    return i + 1 < len(toks) and toks[i + 1].text == text and toks[i + 1].pos == toks[i].end


def _body_ranges(src: str, items: list[rtscan.FnItem]) -> list[tuple[int, int, rtscan.FnItem]]:
    """Byte ranges of each function body (from its `{` to the matching `}`)."""
    toks = rtscan.tokenize(src)
    out = []
    for it in items:
        if not it.body or it.name.startswith("closure@"):
            continue
        clause_end = max((c.line_end for c in it.clauses), default=0)
        for k, t in enumerate(toks):
            if t.line >= it.body[0] and t.line > clause_end - (0 if clause_end else 1) and t.text == "{" and t.kind == "punct" and t.line >= it.line_start:
                depth = 0
                for j in range(k, len(toks)):
                    if toks[j].kind == "punct" and toks[j].text == "{":
                        depth += 1
                    elif toks[j].kind == "punct" and toks[j].text == "}":
                        depth -= 1
                        if depth == 0:
                            out.append((toks[k].end, toks[j].pos, it))
                            break
                break
    return out


def proof_spans(src: str) -> list[tuple[int, int]]:
    """Where a source has text for the prover only: `prove! { .. }` and `ghost { .. }`, with nested braces."""
    code = re.sub(r"//[^\n]*", lambda m: " " * len(m[0]), src)
    out = []
    for m in re.finditer(r"\b(?:prove!|ghost)\s*\{", code):
        depth, i = 1, m.end()
        while i < len(code) and depth:
            depth += {"{": 1, "}": -1}.get(code[i], 0)
            i += 1
        out.append((m.start(), i))
    return out


def candidates(src: str, file: str = "<text>", proofs: bool = False) -> list[Mutant]:
    """Every change of one token or statement in a function's body. `proofs` adds those in a `prove!`, which the first sweep still had."""
    items = rtscan.scan_text(src, file)
    ranges = _body_ranges(src, items)
    toks = rtscan.tokenize(src)
    out: list[Mutant] = []

    def owner(pos):
        best = None
        for a, b, it in ranges:
            if a <= pos < b and (best is None or a > best[0]):
                best = (a, b, it)
        return best

    def add(op, i0, i1, orig, repl, it):
        h = hashlib.sha256(f"{file}:{toks[i0].pos}:{op}:{repl}".encode()).hexdigest()[:10]
        out.append(Mutant(f"M-{h}", op, file, it.item_path, toks[i0].line, toks[i0].pos, toks[i1].end, orig, repl))

    for i, t in enumerate(toks):
        o = owner(t.pos)
        if not o:
            continue
        it = o[2]
        prev = toks[i - 1] if i else None
        if t.kind == "punct":
            two = t.text + toks[i + 1].text if _adj(toks, i, toks[i + 1].text if i + 1 < len(toks) else "") else ""
            if two in ("<=", ">=", "==", "!="):
                add("ROR", i, i + 1, two, ROR[two], it)
                continue
            if two in ("&&", "||"):
                add("COR", i, i + 1, two, "||" if two == "&&" else "&&", it)
                continue
            if prev is not None and prev.end == t.pos and prev.text + t.text in ("<=", ">=", "==", "!=", "&&", "||", "->", "=>", "+=", "-=", "*=", "/=", "%="):
                continue  # second half of a two-char operator
            if t.text in "<>" and src[t.pos - 1:t.pos] == " " and src[t.end:t.end + 1] == " ":
                add("ROR", i, i, t.text, ROR[t.text], it)
            elif t.text in AOR and not two.endswith("=") and not _adj(toks, i, ">"):
                spaced = src[t.pos - 1:t.pos] == " " and src[t.end:t.end + 1] == " "
                if spaced:  # binary operator (unary minus and deref are unspaced)
                    add("AOR", i, i, t.text, AOR[t.text], it)
        elif t.kind == "ident" and t.text in ("wrapping_add", "wrapping_sub"):
            add("AOR", i, i, t.text, "wrapping_sub" if t.text == "wrapping_add" else "wrapping_add", it)
        elif t.kind == "num" and re.fullmatch(r"\d+(u8|u16|u32|u64|u128|usize|i8|i16|i32|i64|i128|isize)?", t.text):
            if prev is not None and prev.text == ";" and i + 1 < len(toks) and toks[i + 1].text == "]":
                continue  # array length in a type
            m = re.fullmatch(r"(\d+)(\w*)", t.text)  # the suffix may hold digits: 16u16
            k, suf = int(m.group(1)), m.group(2)
            for r in {k + 1, k - 1, 0} - {k} - ({-1} if k == 0 else set()):
                if r >= 0:
                    add("CRP", i, i, t.text, f"{r}{suf}", it)
        elif t.kind == "ident" and t.text == "if" and not (prev is not None and prev.text == "else" and False):
            depth, j = 0, i + 1
            while j < len(toks) and not (toks[j].text == "{" and depth == 0 and toks[j].kind == "punct"):
                if toks[j].text in "([":
                    depth += 1
                elif toks[j].text in ")]":
                    depth -= 1
                j += 1
            if j < len(toks) and j > i + 1 and toks[i + 1].text != "let":
                cond = src[toks[i + 1].pos:toks[j - 1].end]
                out.append(Mutant(f"M-{hashlib.sha256(f'{file}:{t.pos}:COR'.encode()).hexdigest()[:10]}", "COR", file, it.item_path, t.line,
                                  toks[i + 1].pos, toks[j - 1].end, cond, f"!({cond})"))
        elif t.kind == "ident" and t.text == "return" and i + 1 < len(toks) and toks[i + 1].text != ";":
            ret = it.ret.strip()
            d = next((v for rx, v in DEFAULTS if rx.search(ret)), None)
            if d:
                j = i + 1
                depth = 0
                while j < len(toks) and not (toks[j].text in (";", "}") and depth == 0):
                    depth += toks[j].text in "([{"
                    depth -= toks[j].text in ")]}"
                    j += 1
                if j > i + 1:
                    orig = src[toks[i + 1].pos:toks[j - 1].end]
                    if orig != d:
                        out.append(Mutant(f"M-{hashlib.sha256(f'{file}:{t.pos}:RVR'.encode()).hexdigest()[:10]}", "RVR", file, it.item_path, t.line,
                                          toks[i + 1].pos, toks[j - 1].end, orig, d))
    # SDL: statements `x = …;`, `x op= …;`, `f(…);`, `x.m(…);` directly inside a body (depth 1)
    for a, b, it in ranges:
        body = src[a:b]
        depth, start = 0, 0
        for k, ch in enumerate(body):
            if ch in "{([":
                depth += 1
            elif ch in "})]":
                depth -= 1
            elif ch == ";" and depth == 0:
                stmt = body[start:k + 1]
                s = stmt.strip()
                if s and not re.match(r"(let|return|break|continue|const|static|use|fn|prove!|ghost)\b", s) and re.match(r"[\w.\[\]*]+\s*([+\-*/%]?=[^=]|\(|\.)", s):
                    lead = len(stmt) - len(stmt.lstrip())
                    p0 = a + start + lead
                    line = src.count("\n", 0, p0) + 1
                    out.append(Mutant(f"M-{hashlib.sha256(f'{file}:{p0}:SDL'.encode()).hexdigest()[:10]}", "SDL", file, it.item_path, line,
                                      p0, a + k + 1, s, ""))
                start = k + 1
            elif ch == "}" and depth == 0:
                start = k + 1
    # RVR on tail expressions: the text after the last top-level statement of a body
    for a, b, it in ranges:
        d = next((v for rx, v in DEFAULTS if rx.search(it.ret.strip())), None)
        if not d:
            continue
        body = src[a:b]
        depth, last = 0, 0
        for k, ch in enumerate(body):
            if ch in "{([":
                depth += 1
            elif ch in "})]":
                depth -= 1
                if depth == 0 and ch == "}" and body[k + 1:].strip() and not body[:k + 1].rstrip().endswith(("else {", "{")):
                    pass
            elif ch == ";" and depth == 0:
                last = k + 1
        tail = body[last:]
        if tail.strip() and tail.strip() != d and not tail.strip().startswith(("let ", "return")):
            lead = len(tail) - len(tail.lstrip())
            p0 = a + last + lead
            p1 = a + last + len(tail.rstrip())
            out.append(Mutant(f"M-{hashlib.sha256(f'{file}:{p0}:RVR-tail'.encode()).hexdigest()[:10]}", "RVR", file, it.item_path,
                              src.count("\n", 0, p0) + 1, p0, p1, src[p0:p1], d))
            # ... or a parameter of the result's own type ("return the argument")
            for name, ty in re.findall(r"(?:^|,)\s*(?:mut\s+)?(\w+)\s*:\s*([^,]+)", it.params or ""):
                if ty.strip() == it.ret.strip() and tail.strip() != name:
                    out.append(Mutant(f"M-{hashlib.sha256(f'{file}:{p0}:RVR-param-{name}'.encode()).hexdigest()[:10]}", "RVR", file,
                                      it.item_path, src.count("\n", 0, p0) + 1, p0, p1, src[p0:p1], name))
    spans = [] if proofs else proof_spans(src)
    return sorted((m for m in out if not any(a <= m.start < b for a, b in spans)), key=lambda m: (m.start, m.op, m.replacement))


def select(muts: list[Mutant], budget: int, seed: int) -> list[Mutant]:
    rng = random.Random(seed)
    pool = list(muts)
    rng.shuffle(pool)
    return sorted(pool[:budget], key=lambda m: (m.start, m.op, m.replacement))
