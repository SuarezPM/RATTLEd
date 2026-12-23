"""BUILD.bazel extraction of rattle_library / rattle_binary rules (Starlark subset, no evaluation)."""
import re
from dataclasses import dataclass, field
from pathlib import Path

RULES = ("rattle_library", "rattle_binary", "rattle_test", "program_test")
ATTRS = ("name", "srcs", "proved", "unproved", "unproved_tests", "axioms", "o3", "whole_program", "deps", "root")


@dataclass
class Rule:
    kind: str
    attrs: dict = field(default_factory=dict)
    line: int = 0

    @property
    def name(self) -> str:
        return self.attrs.get("name", "")

    @property
    def proved(self) -> str:
        v = self.attrs.get("proved")
        return "default" if v is None else v


def _strip_comments(text: str) -> str:
    out = []
    for line in text.splitlines():
        res, q = [], None
        for i, ch in enumerate(line):
            if q:
                res.append(ch)
                if ch == q and line[i - 1] != "\\":
                    q = None
            elif ch in "\"'":
                q = ch
                res.append(ch)
            elif ch == "#":
                break
            else:
                res.append(ch)
        out.append("".join(res))
    return "\n".join(out)


def _split_top(args: str) -> list[str]:
    parts, depth, cur, q = [], 0, [], None
    for i, ch in enumerate(args):
        if q:
            cur.append(ch)
            if ch == q and args[i - 1] != "\\":
                q = None
            continue
        if ch in "\"'":
            q = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur))
    return parts


def _value(v: str):
    v = v.strip()
    if v in ("True", "False"):
        return v
    if re.fullmatch(r'"[^"]*"', v):
        return v[1:-1]
    if v.startswith("["):
        return re.findall(r'"([^"]*)"', v)
    return v  # an expression (glob(...), a variable): kept as text


def parse(text: str) -> list[Rule]:
    text = _strip_comments(text)
    rules = []
    for m in re.finditer(r"\b(" + "|".join(RULES) + r")\s*\(", text):
        start = m.end()
        depth, j = 1, start
        while j < len(text) and depth:
            if text[j] == "(":
                depth += 1
            elif text[j] == ")":
                depth -= 1
            j += 1
        r = Rule(m.group(1), line=text.count("\n", 0, m.start()) + 1)
        for part in _split_top(text[start:j - 1]):
            if "=" in part:
                k, v = part.split("=", 1)
                k = k.strip()
                if k in ATTRS or k.isidentifier():
                    r.attrs[k] = _value(v)
        rules.append(r)
    return rules


def parse_file(path: Path) -> list[Rule]:
    return parse(path.read_text(encoding="utf-8", errors="replace"))


def parse_tree(root: Path) -> dict[str, list[Rule]]:
    out = {}
    for f in sorted(root.rglob("BUILD.bazel")) + sorted(root.rglob("BUILD")):
        if f.is_file():
            rules = parse_file(f)
            if rules:
                pkg = str(f.parent.relative_to(root))
                out["//" + ("" if pkg == "." else pkg)] = rules
    return out
