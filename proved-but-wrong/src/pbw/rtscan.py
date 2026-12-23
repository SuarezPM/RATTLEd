"""Scanner for Rattle `.rt` sources (PB-FR-001).

It tokenizes (strings, raw strings, char literals vs lifetimes, line/block comments, attributes) and
extracts function items with their clause blocks, marks and spans. It never executes anything.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

CLAUSE_KEYWORDS = {"requires", "ensures", "spec", "panics_only_if", "total_if", "always", "canceled"}
MARKS = {"total", "never_panics", "partial", "unconfined"}
FN_QUALIFIERS = {"pub", "unsafe", "const", "async", "extern", "default"}
CONTAINERS = {"impl", "trait", "mod"}

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclass
class Tok:
    kind: str  # ident, punct, str, char, lifetime, num, attr, ghost
    text: str
    line: int
    pos: int
    end: int


@dataclass
class Clause:
    kind: str           # requires, ensures, spec, panics_only_if, total_if (a trailing * is kept in `star`)
    name: str | None
    star: bool
    text: str
    line_start: int
    line_end: int


@dataclass
class FnItem:
    name: str
    item_path: str
    file: str
    line_start: int
    line_end: int
    generics: str
    params: str
    ret: str
    marks: list[str] = field(default_factory=list)
    attrs: list[str] = field(default_factory=list)
    clauses: list[Clause] = field(default_factory=list)
    body: tuple[int, int] | None = None  # (line_start, line_end); None for a declaration `;`
    qualifiers: list[str] = field(default_factory=list)
    in_trait: bool = False
    rattle_name: str = ""   # the generated-goal prefix: modules joined by '-', methods as impl-TYPE-NAME

    @property
    def is_main(self) -> bool:
        return self.name == "main" and "::" not in self.item_path


def tokenize(src: str) -> list[Tok]:
    toks: list[Tok] = []
    i, n, line = 0, len(src), 1

    def add(kind, start, end, l0):
        toks.append(Tok(kind, src[start:end], l0, start, end))

    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c.isspace():
            i += 1
            continue
        if src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if src.startswith("/*", i):
            depth, j = 1, i + 2
            while j < n and depth:
                if src.startswith("/*", j):
                    depth, j = depth + 1, j + 2
                elif src.startswith("*/", j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            line += src.count("\n", i, j)
            i = j
            continue
        m = re.match(r'(?:b|c)?r(#*)"', src[i:i + 300])
        if m and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] == "_")):
            hashes = m.group(1)
            close = '"' + hashes
            j = src.find(close, i + m.end())
            j = n if j < 0 else j + len(close)
            add("str", i, j, line)
            line += src.count("\n", i, j)
            i = j
            continue
        if c == '"' or (c in "bc" and i + 1 < n and src[i + 1] == '"' and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] == "_"))):
            j = i + (2 if c != '"' else 1)
            while j < n and src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            j = min(j + 1, n)
            add("str", i, j, line)
            line += src.count("\n", i, j)
            i = j
            continue
        if c == "'" or (c == "b" and i + 1 < n and src[i + 1] == "'"):
            k = i + (1 if c == "'" else 2)
            m = re.match(r"(\\(?:x[0-9a-fA-F]{2}|u\{[0-9a-fA-F]+\}|.)|[^\\'\n])'", src[k:k + 16])
            if m:
                add("char", i, k + m.end(), line)
                i = k + m.end()
                continue
            m = IDENT.match(src, k)
            if c == "'" and m:
                add("lifetime", i, m.end(), line)
                i = m.end()
                continue
            add("punct", i, i + 1, line)
            i += 1
            continue
        if c == "#" and i + 1 < n and src[i + 1] in "[!":
            j = i + 1
            if src[j] == "!":
                j += 1
            if j < n and src[j] == "[":
                depth, k = 0, j
                while k < n:
                    if src[k] == "[":
                        depth += 1
                    elif src[k] == "]":
                        depth -= 1
                        if depth == 0:
                            break
                    elif src[k] == '"':
                        k += 1
                        while k < n and src[k] != '"':
                            k += 2 if src[k] == "\\" else 1
                    k += 1
                add("attr", i, k + 1, line)
                line += src.count("\n", i, k + 1)
                i = k + 1
                continue
        m = IDENT.match(src, i)
        if m:
            add("ident", i, m.end(), line)
            i = m.end()
            continue
        if c.isascii() and c.isdigit():
            m = re.match(r"[0-9][0-9A-Za-z_.]*", src[i:])
            j = i + m.end()
            if src[j - 1] == ".":
                j -= 1
            add("num", i, j, line)
            i = j
            continue
        if not c.isascii():
            # AnTT text in clauses: Unicode names and operators (≡, ∷, λ, …) are single-char tokens here.
            add("punct", i, i + 1, line)
            i += 1
            continue
        add("punct", i, i + 1, line)
        i += 1
    return toks


def _match(toks: list[Tok], k: int, open_: str, close: str) -> int:
    """Index of the token closing the bracket opened at toks[k]."""
    depth = 0
    for j in range(k, len(toks)):
        t = toks[j].text
        if toks[j].kind == "punct":
            if t == open_:
                depth += 1
            elif t == close:
                depth -= 1
                if depth == 0:
                    return j
    return len(toks) - 1


def _generic_end(toks: list[Tok], k: int) -> int:
    depth = 0
    j = k
    while j < len(toks):
        t = toks[j]
        if t.kind != "punct":
            j += 1
            continue
        if t.text in "[(" and depth > 0:  # `[u8; 8]` or a tuple inside the generic: its `;` ends nothing
            j = _match(toks, j, t.text, "]" if t.text == "[" else ")") + 1
            continue
        if t.text == "<":
            depth += 1
        elif t.text == ">" and not (j > 0 and toks[j - 1].text in "-=" and toks[j - 1].end == t.pos):
            depth -= 1
            if depth == 0:
                return j
        elif t.text in "{;":
            return j - 1
        j += 1
    return len(toks) - 1


def _mark_names(attr: str) -> list[str]:
    inner = attr.lstrip("#!").strip()[1:-1]
    return [w for w in re.findall(r"[A-Za-z_]+", inner.split("(")[0]) if w in MARKS]


def scan_text(src: str, file: str = "<text>") -> list[FnItem]:
    toks = tokenize(src)
    items: list[FnItem] = []
    stack: list[tuple[int, str, str]] = []  # (closing token index, label, kind)
    pending_attrs: list[Tok] = []
    pending_container: tuple[str, str] | None = None
    i = 0
    while i < len(toks):
        while stack and i > stack[-1][0]:
            stack.pop()
        t = toks[i]
        if t.kind == "attr":
            if not t.text.startswith("#!"):
                pending_attrs.append(t)
            i += 1
            continue
        if t.kind == "ident" and t.text == "ghost" and i + 1 < len(toks) and toks[i + 1].text == "{":
            i = _match(toks, i + 1, "{", "}") + 1
            pending_attrs = []
            continue
        if t.kind == "ident" and t.text in CONTAINERS:
            # impl<..> Type for X { / trait Name { / mod name {
            j = i + 1
            label_parts = []
            while j < len(toks) and toks[j].text not in ("{", ";"):
                if toks[j].text == "<" and toks[j].kind == "punct" and not label_parts:
                    j = _generic_end(toks, j) + 1
                    continue
                if toks[j].kind == "ident" and toks[j].text not in ("for", "where", "unsafe", "dyn"):
                    label_parts.append(toks[j].text)
                elif toks[j].text == "<":
                    j = _generic_end(toks, j) + 1
                    continue
                j += 1
            if j < len(toks) and toks[j].text == "{":
                label = label_parts[-1] if t.text == "impl" and label_parts else (label_parts[0] if label_parts else "_")
                if t.text == "impl" and "for" in [x.text for x in toks[i:j]]:
                    label = label_parts[-1] if label_parts else "_"
                end = _match(toks, j, "{", "}")
                seg = label
                if t.text == "impl":
                    # Rattle names an impl after its self type with its arguments: impl Atomic<u32> → impl-Atomic-u32
                    k0 = i + 1
                    if toks[k0].text == "<":
                        k0 = _generic_end(toks, k0) + 1
                    hdr = toks[k0:j]
                    fors = [n for n, x in enumerate(hdr) if x.kind == "ident" and x.text == "for"]
                    trait_part = []
                    if fors:
                        trait_part = [x.text for x in hdr[:fors[0]] if x.kind == "ident" and x.text not in ("dyn", "mut", "const")] + ["for"]
                        hdr = hdr[fors[0] + 1:]
                    wh = [n for n, x in enumerate(hdr) if x.kind == "ident" and x.text == "where"]
                    if wh:
                        hdr = hdr[:wh[0]]
                    idents = [x.text for x in hdr if x.kind == "ident" and x.text not in ("dyn", "mut", "const")]
                    seg = "impl-" + "-".join(trait_part + idents) if idents else "impl-" + label
                stack.append((end, label, t.text, seg))
                i = j + 1
                pending_attrs = []
                continue
            i = j + 1
            pending_attrs = []
            continue
        if t.kind == "ident" and t.text == "fn" and i + 1 < len(toks) and toks[i + 1].kind == "ident":
            # qualifiers before `fn`
            q, k = [], i - 1
            while k >= 0 and (toks[k].text in FN_QUALIFIERS or toks[k].kind == "str" or (toks[k].text in "()" and k > 0) or toks[k].text == "crate"):
                if toks[k].kind == "ident":
                    q.append(toks[k].text)
                k -= 1
            name_tok = toks[i + 1]
            j = i + 2
            generics = ""
            if j < len(toks) and toks[j].text == "<":
                ge = _generic_end(toks, j)
                generics = src[toks[j].pos:toks[ge].end]
                j = ge + 1
            params = ""
            if j < len(toks) and toks[j].text == "(":
                pe = _match(toks, j, "(", ")")
                params = src[toks[j].pos + 1:toks[pe].pos]
                j = pe + 1
            ret_start = j
            clauses: list[Clause] = []
            ret = ""
            # Return type and where-clause run until the first clause keyword, `{` or `;`.
            while j < len(toks):
                tj = toks[j]
                if tj.kind == "ident" and tj.text in CLAUSE_KEYWORDS and _is_clause_start(toks, j):
                    break
                if tj.text in ("{", ";") and tj.kind == "punct":
                    break
                if tj.text == "<" and tj.kind == "punct":
                    j = _generic_end(toks, j) + 1
                    continue
                if tj.text == "(" and tj.kind == "punct":
                    j = _match(toks, j, "(", ")") + 1
                    continue
                if tj.text == "[" and tj.kind == "punct":
                    j = _match(toks, j, "[", "]") + 1
                    continue
                j += 1
            if ret_start < j:
                ret = src[toks[ret_start].pos:toks[j - 1].end].strip()
                ret = ret[2:].strip() if ret.startswith("->") else ret
            while j < len(toks) and toks[j].kind == "ident" and toks[j].text in CLAUSE_KEYWORDS and _is_clause_start(toks, j):
                kw = toks[j]
                star = j + 1 < len(toks) and toks[j + 1].text == "*" and toks[j + 1].pos == kw.end
                k = j + (2 if star else 1)
                cname = None
                if k < len(toks) and toks[k].kind == "ident" and k + 1 < len(toks) and toks[k + 1].text == "{":
                    cname = toks[k].text
                    k += 1
                if k < len(toks) and toks[k].text == "{":
                    ce = _match(toks, k, "{", "}")
                    clauses.append(Clause(kw.text, cname, star, src[toks[k].pos + 1:toks[ce].pos].strip(), kw.line, toks[ce].line))
                    j = ce + 1
                    if j < len(toks) and toks[j].text == ";" and toks[j].kind == "punct":
                        j += 1  # trait declarations end clauses with `;`
                else:
                    break
                # a where-clause may follow clauses
                while j < len(toks) and toks[j].kind == "ident" and toks[j].text == "where":
                    while j < len(toks) and toks[j].text not in ("{", ";"):
                        j += 1
            body = None
            path = "::".join([s[1] for s in stack] + [name_tok.text])
            line_end = toks[j - 1].line if j > 0 else name_tok.line
            if j < len(toks) and toks[j].text == "{":
                be = _match(toks, j, "{", "}")
                body = (toks[j].line, toks[be].line)
                line_end = toks[be].line
                stack.append((be, name_tok.text, "fn"))  # descend: nested fns and closures carry clauses too
                next_i = j + 1
            else:
                next_i = j + 1
            attrs = [a.text for a in pending_attrs]
            marks = sorted({m for a in attrs for m in _mark_names(a)})
            start_line = pending_attrs[0].line if pending_attrs else t.line
            rname = "-".join([(s[3] if len(s) > 3 else s[1]) for s in stack if s[2] in ("mod", "impl", "trait")] + [name_tok.text])
            items.append(FnItem(name_tok.text, path, file, start_line, line_end, generics, params.strip(), ret,
                                marks, attrs, clauses, body, list(reversed(q)), any(s[2] == "trait" for s in stack), rname))
            pending_attrs = []
            i = next_i
            continue
        if t.kind == "ident" and t.text in CLAUSE_KEYWORDS and _is_clause_start(toks, i):
            # Clauses outside a fn signature: a closure `|x: T| -> U requires {..} ensures {..} { body }`.
            clauses, j = _clauses(src, toks, i)
            k = i - 1
            while k >= 0 and toks[k].text != "|":
                k -= 1
            closing = k
            k -= 1
            while k >= 0 and toks[k].text != "|":
                k -= 1
            params = src[toks[k].end:toks[closing].pos] if k >= 0 else ""
            body = None
            line_end = clauses[-1].line_end if clauses else t.line
            if j < len(toks) and toks[j].text == "{":
                be = _match(toks, j, "{", "}")
                body = (toks[j].line, toks[be].line)
                line_end = toks[be].line
                stack.append((be, f"closure@{t.line}", "closure"))
                j += 1
            path = "::".join([s[1] for s in stack[:-1 if body else None]] + [f"closure@{t.line}"])
            items.append(FnItem(f"closure@{t.line}", path, file, toks[k].line if k >= 0 else t.line, line_end, "", params.strip(), "",
                                [], [], clauses, body, ["closure"], False))
            i = j
            continue
        if t.kind == "punct" and t.text in (";", "}"):
            pending_attrs = []
        elif t.kind == "ident" and t.text in ("struct", "enum", "const", "static", "type", "use", "let"):
            pending_attrs = []
        i += 1
    return items


def _clauses(src: str, toks: list[Tok], j: int) -> tuple[list[Clause], int]:
    out: list[Clause] = []
    while j < len(toks) and toks[j].kind == "ident" and toks[j].text in CLAUSE_KEYWORDS and _is_clause_start(toks, j):
        kw = toks[j]
        star = j + 1 < len(toks) and toks[j + 1].text == "*" and toks[j + 1].pos == kw.end
        k = j + (2 if star else 1)
        cname = None
        if toks[k].kind == "ident" and toks[k + 1].text == "{":
            cname = toks[k].text
            k += 1
        ce = _match(toks, k, "{", "}")
        out.append(Clause(kw.text, cname, star, src[toks[k].pos + 1:toks[ce].pos].strip(), kw.line, toks[ce].line))
        j = ce + 1
        if j < len(toks) and toks[j].text == ";":
            j += 1
    return out, j


def _is_clause_start(toks: list[Tok], j: int) -> bool:
    """`requires {`, `ensures NAME {`, `ensures* {`."""
    k = j + 1
    if k < len(toks) and toks[k].text == "*":
        k += 1
    if k < len(toks) and toks[k].text == "{":
        return True
    return k + 1 < len(toks) and toks[k].kind == "ident" and toks[k + 1].text == "{"


def scan_file(path: Path, root: Path | None = None) -> list[FnItem]:
    text = path.read_text(encoding="utf-8", errors="replace")
    rel = str(path.relative_to(root)) if root else str(path)
    return scan_text(text, rel)


def grep_baseline(src: str) -> int:
    """Count of lines that start with a clause keyword followed by an optional name/star and `{`."""
    return len(re.findall(r"(?m)^\s*(requires|ensures|spec|panics_only_if|total_if|always|canceled)\*?(\s+[A-Za-z_][A-Za-z0-9_-]*)?\s*\{", src))
