"""PB-T032: coilregex against Go's `regexp` with Longest() (leftmost-longest, as coilregex promises).

The driver is the entry's own cli, which runs many cases in one process. Differences between the two languages that
are not disagreements, and how a pattern is translated for Go: `\\s` has byte 11 (VT) in coilregex and not in Go.
Go takes more patterns, so a refusal is judged by the grammar in coilregex's README (`accepts`).

Usage: python -m pbw.diff.regex WORK CASES SEED [--literals]"""
import json
import random
import re
import struct
import subprocess
import sys
from pathlib import Path

from rattle_lab import corpus

from . import build

ENTRY = "ce:iluebbe-coilregex@c6cdef8e777c"
SPECIAL = b"\\.[]{}()*+?|^$"
ALPHABET = b"ab01_- \n\x0b\xe9.A"


# The grammar of coilregex's README, for `accepts`.
SIGN = rb"!-/:-@\[-`{-~"
MEMBER = rb"(?:[^\\\[\]^-]|\\[nrt" + SIGN + rb"])"
ITEM = re.compile(rb"\\[dws]|(" + MEMBER + rb")(?:-(" + MEMBER + rb"))?")
ATOM = re.compile(rb"\\[dwsDWSnrt" + SIGN + rb"]|[^\\\[\](){}*+?|^$]")  # a dot is one too


def _set_end(p: bytes, i: int) -> int | None:
    """Where the brackets that open before i close, or None. A minus sign is for a range, or stands at the end."""
    i += p[i:i + 1] == b"^"
    first = i
    while p[i:i + 1] != b"]":
        if p[i:i + 2] == b"-]":
            return i + 2
        m = ITEM.match(p, i)
        if not m:
            return None
        if m[2]:
            a, b = ({b"\\n": b"\n", b"\\r": b"\r", b"\\t": b"\t"}.get(x, x[-1:]) for x in m.groups())
            if b < a:
                return None
        i = m.end()
    return i + 1 if i > first else None


def accepts(p: bytes) -> bool:
    """Whether the pattern is in the table of the README, with groups up to 100 deep."""
    i, depth, atom = 0, 0, False  # atom: whether *, + or ? may follow
    while i < len(p):
        c, i = p[i:i + 1], i + 1
        if c in b"*+?":
            if not atom:
                return False
            atom = False
            continue
        atom = c not in b"(|"
        if c in b"()":
            depth += 1 if c == b"(" else -1
            if not 0 <= depth <= 100:
                return False
        elif c != b"|":
            m = ATOM.match(p, i - 1)
            i = _set_end(p, i) if c == b"[" else m and m.end()
            if i is None:
                return False
    return depth == 0


def for_go(p: bytes) -> bytes:
    out, i, inside = b"", 0, False
    while i < len(p):
        c = p[i:i + 1]
        if c == b"\\" and i + 1 < len(p):
            two = p[i:i + 2]
            if two == b"\\s":
                two = b"\\x09-\\x0d " if inside else b"[\\x09-\\x0d ]"
            elif two == b"\\S":
                two = b"[^\\x09-\\x0d ]"
            out, i = out + two, i + 2
            continue
        inside = c == b"[" or (inside and c != b"]")
        out, i = out + c, i + 1
    return out


def _literal(r: random.Random, inside: bool = False) -> bytes:
    c = bytes([r.choice(ALPHABET)])
    if c == b"\n" and r.random() < .5:
        return b"\\n"
    return b"\\" + c if c in (b"\\", b"[", b"]", b"^", b"-") and inside or c in [bytes([x]) for x in SPECIAL] and not inside else c


def _set(r: random.Random) -> bytes:
    items = []
    for _ in range(r.choice([0] + 10 * [1, 2, 3])):
        k = r.random()
        if k < .4:
            items.append(_literal(r, True))
        elif k < .7:
            a, b = sorted(r.choices(b"0123abcXYZ", k=2))
            items.append(bytes([a, 45, b]))
        else:
            items.append(r.choice([b"\\d", b"\\w", b"\\s"]))
    return b"[" + (b"^" if r.random() < .3 else b"") + b"".join(items) + (b"-" if r.random() < .15 else b"") + b"]"


def pattern(r: random.Random, depth: int = 3, literals: bool = False) -> bytes:
    if literals:
        return b"".join(_literal(r) for _ in range(r.randint(1, 4)))

    def atom(d: int) -> bytes:
        k = r.random()
        if d and k < .3:
            return b"(" + alternatives(d - 1) + b")"
        if k < .7:
            return _literal(r)
        return _set(r) if k < .85 else r.choice([b".", b"\\d", b"\\w", b"\\s", b"\\D", b"\\W", b"\\S"])

    def alternatives(d: int) -> bytes:
        return b"|".join(b"".join(atom(d) + r.choice([b"", b"", b"", b"*", b"+", b"?"]) for _ in range(r.choice([0, 1, 1, 2, 2, 3])))
                         for _ in range(r.choice([1, 1, 2, 3])))
    if r.random() < .005:  # around the limit of 100
        k = r.randint(98, 102)
        return b"(" * k + _literal(r) + b")" * k
    p = alternatives(depth)
    if p and r.random() < .05:  # a small change, for what lies at the edge of the grammar
        i = r.randrange(len(p))
        p = p[:i] + bytes([r.choice(SPECIAL + b"-a")]) + p[i + r.randint(0, 1):]
    return p


def cases(n: int, seed: int, literals: bool = False) -> list[tuple[bytes, bytes]]:
    r = random.Random(seed)
    return [(pattern(r, literals=literals), bytes(r.choice(ALPHABET) for _ in range(r.randint(0, 12)))) for _ in range(n)]


def encode(cs, go: bool = False) -> bytes:
    f = for_go if go else (lambda p: p)
    return b"".join(struct.pack("<I", len(x)) + x for p, t in cs for x in (f(p), t))


def decode(out: bytes) -> list[tuple]:
    res, i = [], 0
    while i < len(out):
        flag, i = out[i], i + 1
        if flag & 4:
            res.append((flag, *struct.unpack_from("<II", out, i)))
            i += 8
        else:
            res.append((flag,))
    return res


def disagree(a: tuple, b: tuple, p: bytes | None = None) -> bool:
    if p is not None and accepts(p) != (a[0] != 0):
        return True
    return a[0] != 0 and a != b


class Pair:
    def __init__(self, work: Path):
        entry = next(j for j in map(json.loads, (corpus.CORPUS / "manifest.v1.jsonl").read_text().splitlines()) if j["id"] == ENTRY)
        self.exe = build.program(corpus.checkout(entry), [("coilregex", "coilregex/src/lib.rt"), ("coilregex_cli", "cli/src/main.rs")], work)
        self.go = work / "regexp_go"
        subprocess.run(["go", "build", "-o", str(self.go), str(Path(__file__).parent / "adapters" / "regexp_go" / "main.go")], check=True)

    def outcomes(self, cs) -> list[tuple[tuple, tuple]]:
        a = build.run(self.exe, encode(cs))
        if a.returncode != 0:
            raise RuntimeError(f"the entry's program ended with {a.returncode}: {a.stderr[:300]!r}")
        b = subprocess.run([str(self.go)], input=encode(cs, True), capture_output=True, check=True)
        a, b = decode(a.stdout), decode(b.stdout)
        assert len(a) == len(b) == len(cs)
        return list(zip(a, b))

    def minimize(self, case: tuple[bytes, bytes]) -> tuple[bytes, bytes]:
        while True:
            p, t = case
            smaller = [(p[:i] + p[i + 1:], t) for i in range(len(p))] + [(p, t[:i] + t[i + 1:]) for i in range(len(t))]
            bad = [c for c, (a, b) in zip(smaller, self.outcomes(smaller)) if disagree(a, b, c[0])] if smaller else []
            if not bad:
                return case
            case = bad[0]


def main(argv: list[str]) -> int:
    work, n, seed = Path(argv[0]).resolve(), int(argv[1]), int(argv[2])
    pair = Pair(work)
    cs = cases(n, seed, "--literals" in argv)
    res = pair.outcomes(cs)
    bad = [(c, a, b) for c, (a, b) in zip(cs, res) if disagree(a, b, c[0])]
    row = {"pair": "coilregex↔go-regexp-longest", "entry": ENTRY, "seed": seed, "cases": n, "literals_only": "--literals" in argv,
           "both_accept": sum(a[0] != 0 and b[0] != 0 for a, b in res), "refused_by_entry": sum(a[0] == 0 for a, _ in res),
           "matched": sum(bool(a[0] & 4) for a, _ in res), "disagreements": len(bad),
           "minimized": sorted({tuple(x.decode("latin-1") for x in pair.minimize(c)) for c, _, _ in bad[:20]})}
    print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
