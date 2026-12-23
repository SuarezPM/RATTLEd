"""PB-T033: coilson and rason against strict RFC 8259 in Python (adapters/json_ref.py). rattle-json@9ff71e9 is left out:
the pinned compiler refuses it (`use value::Value` in a submodule), as in the corpus build.

Each entry reads a text and writes it back; the reference reads both, and the two values have to be equal. Labels:
  accepts-invalid / refuses-valid   the verdicts differ on a text that RFC 8259 decides
  value                             both take it, and what the entry writes is another value (or no JSON)
  precision                         equal only as binary64, which RFC 8259 §6 allows
  range                             a number beyond binary64, whose treatment §6 leaves open
Duplicate keys: the last one counts (§4 leaves it open). Texts nest at most 12 deep (§9 allows a limit).

Usage: python -m pbw.diff.json_pair WORK ENTRY CASES SEED"""
import collections
import json
import math
import random
import struct
import sys
from decimal import Decimal
from pathlib import Path

from rattle_lab import corpus

from . import build
from .adapters import json_ref

DRIVERS = Path(__file__).parent / "drivers"
ENTRIES = {
    "coilson": ("ce:iluebbe-coilson@", [("coilson", "coilson/src/lib.rt")], "cli/src/main.rs"),
    "rason": ("ce:relationalproof-rason@", [("rason", "src/lib.rt")], None),
}


def entry(prefix: str) -> dict:
    return next(j for j in map(json.loads, (corpus.CORPUS / "manifest.v1.jsonl").read_text().splitlines()) if j["id"].startswith(prefix))


def value(data: bytes, number=Decimal):
    """The value with exact numbers, as nested tuples; None if the text isn't JSON."""
    try:
        v = json.loads(data.decode("utf-8", "strict"), parse_float=number, parse_int=number, parse_constant=json_ref._reject_constant)
    except (ValueError, RecursionError):
        return None

    def tag(x):
        if isinstance(x, dict):
            return ("object", tuple(sorted((k, tag(y)) for k, y in x.items())))
        if isinstance(x, list):
            return ("array", tuple(map(tag, x)))
        return (type(x).__name__, x)
    return tag(v)


def out_of_range(data: bytes) -> bool:
    found = []
    try:
        json.loads(data.decode("utf-8", "replace"), parse_float=lambda s: found.append(math.isinf(float(s))), parse_int=lambda s: found.append(len(s) > 308))
    except (ValueError, RecursionError):
        return False
    return any(found)


def label(data: bytes, answer: bytes | None) -> str | None:
    if out_of_range(data):
        return "range"
    accepts = json_ref.parse(data)[0] == "accept"
    if accepts != (answer is not None):
        return "refuses-valid" if accepts else "accepts-invalid"
    if not accepts or value(data) == value(answer):
        return None
    return "precision" if value(data, float) == value(answer, float) else "value"


NUMBERS = [b"0", b"-0", b"-0.0", b"1", b"-1", b"10", b"0.1", b"1e5", b"1E+2", b"2e-3", b"1.5e300", b"123456789012345678901", b"9007199254740993",
           b"18446744073709551615", b"18446744073709551616", b"-9223372036854775808", b"-9223372036854775809", b"5e-324", b"1e-400", b"0.30000000000000004",
           b"1.7976931348623157e308", b"2.2250738585072011e-308", b"100000000000000000000000", b"1e23", b"0e10", b"0.000001", b"1e-7"]
STRINGS = [b"", b"a", b"\\n", b"\\\"", b"\\\\", b"\\/", b"\\b\\f\\r\\t", b"\\u0041", b"\\u00e9", b"\\u0000", b"\\u001f", b"\\uD834\\uDD1E", b"\\ud834\\udd1e", "é".encode(),
           "€𝄞".encode(), b"\\uDBFF\\uDFFF", b"\\uD800\\uDC00", b"\x7f", b"\\u2028", b"\\uFFFF", b"\\uFfFe", b"<>&'", b"key", b"b"]

# a few strings have one of these in place of a good part
BAD = [b"\x1f", b"\x00", b"\\u00g0", b"\\u00G0", b"\\u00/0", b"\\u00:0", b"\\uD800\\uDBFF", b"\\uDBFF\\uE000", b"\\uDBFF\\u0041", b"\\uDC00", b"\\uDBFF", b"\\u123", b"\\a", b"\\'", b"\xc0\xaf", b"\xf4\x90\x80\x80"]


def text(r: random.Random, depth: int = 5) -> bytes:
    space = lambda: r.choice([b"", b"", b"", b"", b" ", b"\n", b"\t\r"])
    string = lambda: b'"' + b"".join(r.choice(STRINGS) for _ in range(r.randint(0, 3))) + (r.choice(BAD) if r.random() < .02 else b"") + b'"'
    close = lambda c: c if r.random() < .99 else r.choice([b"]", b"}", b""])
    k = r.random()
    if depth and k < .25:
        body = b"[" + space() + b",".join(text(r, depth - 1) for _ in range(r.randint(0, 3))) + close(b"]")
    elif depth and k < .5:
        body = b"{" + space() + b",".join(space() + string() + space() + b":" + text(r, depth - 1) for _ in range(r.randint(0, 3))) + close(b"}")
    elif k < .65:
        body = string()
    elif k < .9:
        body = r.choice(NUMBERS) if r.random() < .7 else repr(r.choice([r.random(), r.uniform(-1e18, 1e18), r.randint(-2**70, 2**70), 10 ** r.uniform(-300, 300)])).encode()
    else:
        body = r.choice([b"true", b"false", b"null"])
    return space() + body + space()


def cases(n: int, seed: int) -> list[bytes]:
    r = random.Random(seed)
    out = []
    for _ in range(n):
        t = text(r)
        if r.random() < .5:  # an edit at the byte level, which mostly breaks the text
            for _ in range(r.randint(1, 2)):
                i = r.randrange(len(t) + 1)
                t = t[:i] + r.choice([b"", b"", b"0", b".", b"-", b"+", b"e", b",", b'"', b"\\", b"]", b"}", b"[", b" ", b"\x00", b"\x0b", b"\xff", b"\xc3", b"\xed\xa0\x80", b"\\u", b"\\uD800", b"\xef\xbb\xbf", b"/", b"N", b"'"]) + t[i + r.randint(0, 1):]
        out.append(t)
    return out


def encode(cs: list[bytes]) -> bytes:
    return b"".join(b"\0" + struct.pack("<I", len(c)) + c for c in cs)


def decode(out: bytes) -> list[bytes | None]:
    res, i = [], 0
    while i < len(out):
        if out[i] == 0:
            res.append(None)
            i += 1
            continue
        n = struct.unpack_from("<I", out, i + 1)[0]
        res.append(out[i + 5:i + 5 + n])
        i += 5 + n
    return res


class Pair:
    def __init__(self, name: str, work: Path):
        prefix, crates, main = ENTRIES[name]
        self.entry = entry(prefix)
        root = corpus.checkout(self.entry)
        driver = root / main if main else DRIVERS / name / "main.rt"
        self.exe = build.program(root, [*crates, ("driver", str(driver))], work)

    def answers(self, cs: list[bytes]) -> list[bytes | None]:
        r = build.run(self.exe, encode(cs))
        if r.returncode != 0:
            if len(cs) == 1:
                return [b"\xffthe program ended with %d" % r.returncode]  # a crash: no JSON, so a disagreement on every text
            m = len(cs) // 2
            return self.answers(cs[:m]) + self.answers(cs[m:])
        out = decode(r.stdout)
        assert len(out) == len(cs)
        return out

    def minimize(self, c: bytes, want: str) -> bytes:
        while True:
            smaller = sorted({c[:i] + c[i + k:] for k in (1, 2, 3, 6, len(c) // 2) if k for i in range(len(c) - k + 1)}, key=len)
            c2 = next((s for s, a in zip(smaller, self.answers(smaller)) if label(s, a) == want), None) if smaller else None
            if c2 is None:
                return c
            c = c2


def main(argv: list[str]) -> int:
    work, name, n, seed = Path(argv[0]).resolve(), argv[1], int(argv[2]), int(argv[3])
    pair = Pair(name, work)
    suite = {f.name: f.read_bytes() for f in sorted((corpus.CORPUS.parent / "refdata/JSONTestSuite/test_parsing").glob("*.json"))}
    flat = {k: v for k, v in suite.items() if v.count(b"[") < 100}  # the two about depth are run apart
    wrong = [k for (k, v), a in zip(flat.items(), pair.answers(list(flat.values()))) if k[0] in "yn" and (k[0] == "y") != (a is not None and not a.startswith(b"\xff"))]
    cs = cases(n, seed)
    labels = [label(c, a) for c, a in zip(cs, pair.answers(cs))]
    first: dict[str, list[bytes]] = {}
    for c, l in zip(cs, labels):
        if l and l != "range" and len(first.setdefault(l, [])) < 12:
            first[l].append(c)
    row = {"pair": f"{name}↔python-json-strict", "entry": pair.entry["id"], "seed": seed, "cases": n,
           "valid": sum(json_ref.parse(c)[0] == "accept" for c in cs), "suite": {"files": len(flat), "wrong": wrong},
           "labels": dict(collections.Counter(l for l in labels if l)),
           "minimized": {l: sorted({repr(pair.minimize(c, l))[2:-1] for c in v}) for l, v in first.items()}}
    print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
