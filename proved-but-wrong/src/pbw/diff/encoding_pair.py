"""PB-T034: coilback (hex, Base64) and rattle-base32 against RFC 4648, and textcheck against UTF-8 (RFC 3629).

What an entry's README documents is part of its reference: coilback decodes only what its encoder writes, plus capital
hex digits; rattle-base32 ignores spaces and `-`, takes small letters and makes `=` optional. Labels:
  value, accepts-invalid, refuses-valid   the entry differs from that reference
  pad-count, trailing-bits                an acceptance that RFC 4648 §3.2 and §3.5 leave to the decoder
textcheck runs once per case, since it reads one stream: every field of its --json report is compared.

Usage: python -m pbw.diff.encoding_pair WORK coilback|base32|textcheck CASES SEED"""
import base64
import collections
import json
import random
import re
import struct
import subprocess
import sys
from pathlib import Path

from rattle_lab import corpus, sandbox

from . import build
from .json_pair import DRIVERS, decode, entry

B64 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
B32 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"


def hex_ref(d: bytes):
    return bytes.fromhex(d.decode()) if re.fullmatch(rb"(?:[0-9a-fA-F]{2})*", d) else None


def base64_ref(d: bytes):
    """Exactly the texts that the encoder writes (padding needed, unused bits 0)."""
    if len(d) % 4 or not re.fullmatch(rb"[A-Za-z0-9+/]*={0,2}", d):
        return None
    try:
        out = base64.b64decode(d, validate=True)
    except ValueError:
        return None
    return out if base64.b64encode(out) == d else None


def base32_ref(d: bytes):
    """(bytes or None, what the RFC leaves open)."""
    try:
        d.decode("utf-8")
    except UnicodeDecodeError:
        return None, None
    t = re.sub(rb"[\t\n\x0c\r -]", b"", d).upper()
    m = re.fullmatch(rb"([A-Z2-7]+)(=*)", t)
    if not m or len(m[1]) % 8 in (1, 3, 6):  # no number of bytes has that many digits
        return None, None
    need = -len(m[1]) % 8
    out = base64.b32decode(m[1] + b"=" * need)
    if m[2] and len(m[2]) != need:
        return out, "pad-count"
    return out, None if base64.b32encode(out).rstrip(b"=") == m[1] else "trailing-bits"


def label(op: int | str, data: bytes, answer: bytes | None) -> str | None:
    loose = None
    if op == "base32":
        want, loose = base32_ref(data)
    else:
        want = [lambda d: d.hex().encode(), hex_ref, base64.b64encode, base64_ref][op](data)
    if (want is None) != (answer is None):
        return loose or ("accepts-invalid" if want is None else "refuses-valid")
    return (None if want is None else loose) if want == answer else "value"


def textcheck_ref(d: bytes) -> dict:
    errors, i = [], 0
    while i < len(d):  # Python reports the longest valid prefix of an incomplete sequence as one error
        try:
            d[i:].decode("utf-8")
            break
        except UnicodeDecodeError as e:
            errors.append(i + e.start)
            i += e.end
    lines = d.split(b"\n")
    ended = [x[:-1] if x.endswith(b"\r") else x for x in lines[:-1]] + ([lines[-1]] if lines[-1] else [])
    first = {"offset": errors[0], "line": d[:errors[0]].count(b"\n") + 1, "byte": d[errors[0]]} if errors else None
    return {"bytes": len(d), "lines": len(ended), "empty": sum(not x for x in ended), "max_bytes": max(map(len, ended), default=0),
            "lf": len(re.findall(rb"(?<!\r)\n", d)), "crlf": d.count(b"\r\n"), "nul": d.count(0), "bom": d.startswith(b"\xef\xbb\xbf"),
            "invalid": len(errors), "first": first}


def cases(name: str, n: int, seed: int) -> list[tuple]:
    r = random.Random(seed)
    out = []
    for _ in range(n):
        raw = bytes(r.choice([r.randrange(256), 0, 255]) for _ in range(r.randint(0, 14)))
        if name == "textcheck":
            out.append((name, b"".join(r.choice([b"a", b"\n", b"\r\n", b"\r", b"\0", "é".encode(), "€".encode(), "𝄞".encode(), b"\xef\xbb\xbf", b"\xed\xa0\x80",
                                                 b"\xf4\x90\x80\x80", b"\xf0\x9d", b"\xe2\x82", b"\xc0\xaf", b"\xe0\x80", b"\x80", b"\xff", bytes([r.randrange(256)])])
                                       for _ in range(r.randint(0, 10)))))
            continue
        op = "base32" if name == "base32" else r.choice([0, 1, 1, 2, 3, 3])
        if op in (0, 2):
            out.append((op, raw))
            continue
        good = {"base32": base64.b32encode, 1: lambda b: b.hex().encode(), 3: base64.b64encode}[op](raw)
        k = r.random()
        if k < .3 and op != 3:
            good = bytes(r.choice([c, ord(chr(c).swapcase())]) for c in good)
        elif k < .7:
            for _ in range(r.randint(1, 2)):
                i = r.randrange(len(good) + 1)
                good = good[:i] + bytes([r.choice(b"=AZaz09+/-_ 2718\n\x0b\x00\xff" + (B32 if op == "base32" else B64))]) * r.randint(0, 1) + good[i + r.randint(0, 1):]
        elif k < .8:
            good = bytes(r.choice(B32 if op == "base32" else B64) for _ in range(r.randint(0, 12)))
        elif k < .9:
            good = good.rstrip(b"=")
        out.append((op, good))
    return out


class Pair:
    def __init__(self, name: str, work: Path):
        self.name = name
        prefix = {"coilback": "ce:iluebbe-coilback@", "base32": "ce:dalangdalang934-rattle-base32@", "textcheck": "ce:saromanov-textcheck@"}[name]
        self.entry = entry(prefix)
        crates = {"coilback": [("coilback", "coilback/src/lib.rt"), ("driver", "cli/src/main.rs")],
                  "base32": [("rattle_base32", "src/lib.rt"), ("driver", str(DRIVERS / "base32/main.rt"))],
                  "textcheck": [("textcheck", "main.rs")]}[name]
        self.exe = build.program(corpus.checkout(self.entry), crates, work)

    def answers(self, cs: list[tuple]) -> list:
        if self.name == "textcheck":
            loop = ("import json,subprocess,sys\nfor h in json.load(sys.stdin):\n"
                    " r = subprocess.run(['/work/textcheck', '--json'], input=bytes.fromhex(h), capture_output=True)\n"
                    " print(json.dumps([r.returncode, r.stdout.decode('latin-1')]))")
            argv = sandbox.build(["python3", "-I", "-c", loop], self.exe.parent, mem_gib=4)
            p = subprocess.run(argv, input=json.dumps([d.hex() for _, d in cs]).encode(), capture_output=True, check=True)
            return [json.loads(out) if rc == 0 else rc for rc, out in map(json.loads, p.stdout.splitlines())]
        r = build.run(self.exe, b"".join(bytes([op if isinstance(op, int) else 0]) + struct.pack("<I", len(d)) + d for op, d in cs))
        if r.returncode != 0:
            raise RuntimeError(f"{self.entry['id']} ended with {r.returncode}: {r.stderr[:200]!r}")
        return decode(r.stdout)

    def labels(self, cs: list[tuple]) -> list[str | None]:
        out = self.answers(cs)
        assert len(out) == len(cs)
        if self.name == "textcheck":
            return [None if a == textcheck_ref(d) else "value" for (_, d), a in zip(cs, out)]
        return [label(op, d, a) for (op, d), a in zip(cs, out)]

    def minimize(self, c: tuple, want: str) -> bytes:
        while True:
            op, d = c
            smaller = [(op, d[:i] + d[i + 1:]) for i in range(len(d))]
            better = next((s for s, l in zip(smaller, self.labels(smaller)) if l == want), None) if smaller else None
            if better is None:
                return d
            c = better


def main(argv: list[str]) -> int:
    work, name, n, seed = Path(argv[0]).resolve(), argv[1], int(argv[2]), int(argv[3])
    pair = Pair(name, work)
    cs = cases(name, n, seed)
    ls = pair.labels(cs)
    first: dict[str, list] = {}
    for c, l in zip(cs, ls):
        if l and len(first.setdefault(l, [])) < 12:
            first[l].append(c)
    print(json.dumps({"pair": f"{name}↔{'RFC 3629' if name == 'textcheck' else 'RFC 4648'}", "entry": pair.entry["id"], "seed": seed, "cases": n,
                      "labels": dict(collections.Counter(l for l in ls if l)),
                      "minimized": {l: sorted({f"{c[0]} {pair.minimize(c, l)!r}" for c in v}) for l, v in first.items()}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
