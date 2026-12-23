"""PB-T035 and PB-T036: hashes, ciphers and data formats against standard references (adapters/{crypto,data,png}_ref.py).

A case is a tuple whose first item says what to do. Each pair writes it for the entry's own cli or for drivers/NAME, reads the
answers back, and labels a difference. What a README documents is part of the reference. Labels:
  value, accepts-invalid, refuses-valid   the entry differs from the reference
  not-shortest, bad-script                coildiff: too many changes, or steps that don't make the new text
  bad-route                               coilroute: the route doesn't exist or doesn't cost what it says
  changed-buffer                          sidewinder: a refused `open_in_place` changed the text
  trailing-zlib                           rattle-png takes bytes after the zlib stream (the PNG standard doesn't settle it)

Usage: python -m pbw.diff.data_pair WORK PAIR CASES SEED"""
import collections
import json
import random
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

from rattle_lab import corpus, sandbox

from . import build
from .adapters import crypto_ref as cr
from .adapters import data_ref as dr
from .adapters import png_ref as pr
from . import json_pair
from .json_pair import DRIVERS, entry

ZLIB = build.RATTLE_DIR / "examples" / "zlib"
SUITE = Path("/usr/lib/go/src/image/png/testdata/pngsuite")  # Go's copy of PngSuite
EDGES = [0, 1, 15, 16, 17, 55, 56, 57, 63, 64, 65, 111, 112, 119, 120, 127, 128, 129, 255, 256, 257, 383, 384, 385, 511, 512, 513, 639, 640, 895, 896, 1023, 1024, 1025, 1599]


def u32(n: int) -> bytes:
    return struct.pack("<I", n)


class Reader:
    def __init__(self, data: bytes):
        self.data, self.at = data, 0

    def take(self, n: int) -> bytes:
        self.at += n
        assert self.at <= len(self.data)
        return self.data[self.at - n:self.at]

    def number(self, n: int = 4) -> int:
        return int.from_bytes(self.take(n), "little")

    def block(self) -> bytes:
        return self.take(self.number())

    def maybe(self):
        """The drivers' answer: 1 and a block, 0 for none, or another code."""
        code = self.number(1)
        return self.block() if code == 1 else None if code == 0 else code


def verdict(want, got) -> str | None:
    if (want is None) != (got is None):
        return "accepts-invalid" if want is None else "refuses-valid"
    return None if want == got else "value"


def size(r: random.Random) -> int:
    return r.choice(EDGES) if r.random() < .4 else r.randint(0, 200)


class Sha256:
    prefix, crates = "ce:quantumkets385-rattle-sha256sum@", [("sha256", "crate/sha256/src/lib.rt"), ("driver", str(DRIVERS / "sha256/main.rt"))]
    reference = "hashlib (FIPS 180-4)"

    def case(self, r):
        return ("digest", r.randbytes(size(r))) if r.random() < .5 else ("stream", r.choice([0, 1, 2, 54, 55, 62, 63, 64, 126, 127, 128, 255, r.randrange(256)]), r.randbytes(size(r)))

    def write(self, c):
        data = c[1] if c[0] == "digest" else bytes([c[1]]) + c[2]
        return bytes([c[0] == "stream"]) + u32(len(data)) + data

    def read(self, c, rd):
        return rd.maybe()

    def label(self, c, got):
        want = cr.sha256(c[-1])
        return verdict(bytes.fromhex(want) if c[0] == "digest" else want.encode(), got)


class Sidewinder:
    prefix = "ce:oddurs-sidewinder@"
    crates = [("chacha20_spec", "spec/src/lib.rt"), ("chacha20_scalar", "scalar/src/lib.rt"), ("chacha20_simd8", "simd8/src/lib.rt"), ("chacha20_avx2", "avx2/src/lib.rt"),
              ("poly1305", "poly1305/src/lib.rt"), ("chacha20_poly1305_aead", "aead/src/lib.rt"), ("driver", str(DRIVERS / "sidewinder/main.rt"))]
    reference = "OpenSSL by pyca/cryptography (RFC 8439)"

    def case(self, r):
        # all-ones and all-zero bytes reach the carries of Poly1305
        some = lambda n: r.choice([r.randbytes, r.randbytes, r.randbytes, lambda k: b"\xff" * k, bytes])(n)
        key, nonce, text, op = some(32), some(12), some(size(r)), r.randrange(6)
        if op < 3:
            return op, key, nonce, r.choice([0, 1, 2**32 - 1, 2**32 - r.randint(1, 26), r.randrange(2**32)]), text
        if op == 3:
            if r.random() < .3:  # with r = 1 the blocks just add up: aim at the edges of 2^130 - 5 and of the limbs
                n = r.choice([3, 4])
                at = r.choice([2**128 if n == 3 else 0, 2**44 * r.randrange(1, 2**84), 2**88 * r.randrange(1, 2**40)]) + r.randint(-8, 8)
                blocks = [at // 2, at - at // 2, 0] + [0] * (n - 3)
                r.shuffle(blocks)
                return op, b"\1" + bytes(15) + some(16), b"".join((b % 2**128).to_bytes(16, "little") for b in blocks)
            return op, key, text
        aad = some(r.choice([0, 0, 12, 16, 17, r.randint(0, 80)]))
        if op == 4:
            return op, key, nonce, aad, text
        sealed = cr.seal(key, nonce, aad, text)
        if r.random() < .5:  # one wrong bit in the text or the tag
            i = r.choice([r.randrange(len(sealed)), len(sealed) - 1 - r.randrange(16)])
            sealed = sealed[:i] + bytes([sealed[i] ^ 1 << r.randrange(8)]) + sealed[i + 1:]
        elif aad and r.random() < .2:
            aad = aad[:-1]
        return op, key, nonce, aad, sealed

    def write(self, c):
        op, key, *rest = c
        if op < 3:
            data = key + rest[0] + u32(rest[1]) + rest[2]
        elif op == 3:
            data = key + rest[0]
        elif op == 4:
            data = key + rest[0] + u32(len(rest[1])) + rest[1] + rest[2]
        else:
            data = key + rest[0] + rest[2][-16:] + u32(len(rest[1])) + rest[1] + rest[2][:-16]
        return bytes([op]) + u32(len(data)) + data

    def read(self, c, rd):
        return rd.maybe()

    def label(self, c, got):
        op, key, *rest = c
        if got == 2:
            return "changed-buffer"
        want = (cr.chacha20_wrapping(key, rest[1], rest[0], rest[2]) if op < 3 else cr.poly1305(key, rest[0]) if op == 3
                else cr.seal(key, *rest) if op == 4 else cr.open_(key, *rest))
        return verdict(want, got)

    def valid(self, c):  # for `minimize`: the fields whose length is fixed
        return len(c[1]) == 32 and (c[0] == 3 or len(c[2]) == 12) and (c[0] != 5 or len(c[4]) >= 16)


class Kernels(Sidewinder):
    """The machine code that the avx2 crate proves: `rattle build` runs the reference in its place, so it is assembled by AnTT
    and called through ctypes. Texts are whole multiples of a kernel's block."""
    KERNELS = [("Kernel", "kernel_bytes", 128), ("Kernel6x", "kernel6x_bytes", 384), ("Kernel8x", "kernel8x_bytes", 512)]
    CALL = """
import ctypes, mmap, struct, sys
f, keep = [], []  # a mapping that Python drops would be reused for the next kernel
for k in range(3):
    code = open(f"/work/kernel{k}.bin", "rb").read()
    m = mmap.mmap(-1, len(code), prot=mmap.PROT_READ | mmap.PROT_WRITE | mmap.PROT_EXEC)
    m.write(code)
    keep.append(m)
    f.append(ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t)(ctypes.addressof(ctypes.c_char.from_buffer(m))))
data, at = sys.stdin.buffer.read(), 0
while at < len(data):
    k, n = data[at], struct.unpack_from("<I", data, at + 1)[0]
    key, nonce, counter, size = data[at + 5:at + 37], data[at + 37:at + 49], struct.unpack_from("<I", data, at + 49)[0], n - 48
    text = (ctypes.c_ubyte * (size + 64)).from_buffer_copy(data[at + 53:at + 5 + n] + b"\\xa5" * 64)
    f[k](key, counter, nonce, ctypes.addressof(text), size)
    assert bytes(text[size:]) == b"\\xa5" * 64, (k, size, bytes(text[size:]).hex())
    sys.stdout.buffer.write(b"\\1" + struct.pack("<I", size) + bytes(text[:size]))
    at += 5 + n
"""

    def case(self, r):
        k = r.randrange(3)
        return k, r.randbytes(32), r.randbytes(12), r.choice([0, 1, 2**32 - r.randint(1, 26), r.randrange(2**32)]), r.randbytes(self.KERNELS[k][2] * r.randint(0, 4))

    def valid(self, c):
        return super().valid(c) and len(c[4]) % self.KERNELS[c[0]][2] == 0

    def program(self, checkout, work):
        shutil.copytree(checkout, work / "src", ignore=shutil.ignore_patterns(".git"), dirs_exist_ok=True)
        link = work / "src" / ".rattle"
        if not link.is_symlink():
            link.symlink_to(build.RATTLE_DIR.parent)
        for k, (module, name, _) in enumerate(self.KERNELS):
            antt = str(build.RATTLE_DIR / "build/cargo/release/antt")
            r = subprocess.run(sandbox.build([antt, "nf", f"/work/src/avx2/specs/{module}.antt", name], work, mem_gib=8), capture_output=True, text=True, check=True)
            (work / f"kernel{k}.bin").write_bytes(bytes(map(int, re.findall(r"\d+", r.stdout))))
        (work / "call.py").write_text(self.CALL)
        return work / "call.py"


class Csv:
    prefix, crates, reference = "ce:iluebbe-coilcsv@", [("coilcsv", "coilcsv/src/lib.rt"), ("driver", "cli/src/main.rs")], "strict RFC 4180 in Python"

    def case(self, r):
        sep = r.choice([b",", b",", b";", b"\t", b"\0", b"a", b"\xff"])
        parts = [sep, sep, b'"', b'"', b'""', b"\r\n", b"\n", b"\r", b"a", b"b c", b"\0", "é".encode()]
        if r.random() < .3:
            field = lambda: b"".join(r.choice(parts) for _ in range(r.randint(0, 3)))
            return "write", sep, [[field() for _ in range(r.randint(1, 4))] for _ in range(r.randint(0, 4))]
        if r.random() < .5:
            return "read", sep, b"".join(r.choice(parts) for _ in range(r.randint(0, 9)))
        quoted = lambda: b'"' + b"".join(r.choice(parts) for _ in range(r.randint(0, 3))).replace(b'"', b'""') + b'"'
        line = lambda: sep.join(r.choice([quoted(), b"", b"xy", b"1 2"]) for _ in range(r.randint(1, 4)))
        text = b"".join(line() + r.choice([b"\r\n", b"\n"]) for _ in range(r.randint(1, 4)))
        return "read", sep, text[:-1] if r.random() < .2 else text

    def write(self, c):
        op, sep, x = c
        if op == "write":
            x = u32(len(x)) + b"".join(u32(len(row)) + b"".join(u32(len(f)) + f for f in row) for row in x)
        return bytes([op == "write"]) + sep + u32(len(x)) + x

    def read(self, c, rd):
        if c[0] == "write":
            return rd.block()
        return [[rd.block() for _ in range(rd.number())] for _ in range(rd.number())] if rd.number(1) else None

    def label(self, c, got):
        op, sep, x = c
        if op == "read":
            return verdict(dr.csv_records(x, sep), got)
        quote = lambda f: b'"' + f.replace(b'"', b'""') + b'"' if any(y in f for y in (sep, b'"', b"\r", b"\n")) else f
        want = b"".join((b'""' if row == [b""] else sep.join(map(quote, row))) + b"\r\n" for row in x)
        return verdict(want, got) or verdict(x, dr.csv_records(got, sep))

    def valid(self, c):
        return len(c[1]) == 1 and (c[0] == "read" or all(c[2]))


class Date:
    prefix, crates, reference = "ce:iluebbe-coildate@", [("coildate", "coildate/src/lib.rt"), ("driver", "cli/src/main.rs")], "Python datetime"

    def case(self, r):
        y = r.choice([r.randrange(10000), r.randrange(10000), r.randrange(100) * 100, 0, 9999, 10000, 65535])
        k = r.random()
        if k < .35:
            return "new", y, r.choice([r.randint(1, 12), 2, 0, 13, 255]), r.choice([r.randint(1, 31), 28, 29, 30, 31, 0, 32, 255])
        if k < .7:
            return "number", r.choice([r.randrange(3652425), r.randrange(3652425), 365 * r.randrange(10010), 146097 * r.randrange(26) + r.randint(0, 3), 3652424, 3652425, 2**32 - 1])
        text = f"{y % 10000:04}-{r.choice([r.randint(1, 12), 2, 0, 13]):02}-{r.choice([r.randint(1, 31), 29, 0, 32]):02}".encode()
        if r.random() < .4:
            i = r.randrange(11)
            text = text[:i] + r.choice([b"", b"0", b"-", b"/", b":", b" ", b"+", b"T", b"\xff"]) + text[i + r.randint(0, 1):]
        return "read", text

    def write(self, c):
        data = struct.pack("<HBB", *c[1:]) if c[0] == "new" else u32(c[1]) if c[0] == "number" else c[1]
        return bytes([["new", "number", "read"].index(c[0])]) + u32(len(data)) + data

    def read(self, c, rd):
        return (rd.number(2), rd.number(1), rd.number(1), rd.number(), rd.number(1), rd.take(10)) if rd.number(1) else None

    def label(self, c, got):
        if c[0] == "number":
            return verdict(dr.date_of_number(c[1]), got)
        if c[0] == "new":
            return verdict(dr.date_facts(*c[1:]) if c[1] < 10000 else None, got)
        t = c[1]
        ok = len(t) == 10 and t[4:5] == t[7:8] == b"-" and all(48 <= x <= 57 for x in t[:4] + t[5:7] + t[8:])
        return verdict(dr.date_facts(int(t[:4]), int(t[5:7]), int(t[8:])) if ok else None, got)


class Diff:
    prefix, crates, reference = "ce:iluebbe-coildiff@", [("coildiff", "coildiff/src/lib.rt"), ("driver", "cli/src/main.rs")], "table of longest common subsequences"

    def case(self, r):
        letters = b"abcdefgh"[:r.choice([1, 2, 2, 3, 8])]
        n = r.choice([4, 8, 12, 12, 40])
        old = bytes(r.choice(letters) for _ in range(r.randint(0, n)))
        if r.random() < .5:
            return old, bytes(r.choice(letters) for _ in range(r.randint(0, n)))
        new = bytearray(old)
        for _ in range(r.randint(0, 4)):
            i = r.randint(0, len(new))
            new[i:i + r.randint(0, 3)] = bytes(r.choice(letters) for _ in range(r.randint(0, 3)))
        return old, bytes(new)

    def write(self, c):
        return b"".join(u32(len(x)) + x for x in c)

    def read(self, c, rd):
        return rd.block()

    def label(self, c, got):
        old, new = c
        i, out = 0, bytearray()
        for step in got:
            if step == 43:  # Insert takes the next element of the new text
                out += new[len(out):len(out) + 1] or b"\0" * (len(new) + 2)
            else:
                if step == 61:
                    out += old[i:i + 1]
                i += 1
        if i != len(old) or bytes(out) != new:
            return "bad-script"
        return None if len(got) - got.count(b"=") == dr.changes(old, new) else "not-shortest"


class Route:
    prefix, crates, reference = "ce:iluebbe-coilroute@", [("coilroute", "coilroute/src/lib.rt"), ("driver", "cli/src/main.rs")], "Bellman-Ford in Python"

    def case(self, r):
        n = r.choice([0, 1, 2, 3, 4, 6, 10])
        cost = r.choice([lambda: r.randint(0, 3), lambda: r.randint(0, 100), lambda: r.choice([0, 2**64 - 1, 2**64 - 2, 2**63, 2**32, 1])])
        place = lambda: r.randrange(n + 1) if r.random() < .97 else r.choice([n + 5, 2**32 - 1])
        return r.randint(0, n), r.randint(0, n), [[(place(), cost()) for _ in range(r.choice([0, 1, 2, 3, 5]))] for _ in range(n)]

    def write(self, c):
        return u32(c[0]) + u32(c[1]) + u32(len(c[2])) + b"".join(u32(len(es)) + b"".join(u32(t) + struct.pack("<Q", w) for t, w in es) for es in c[2])

    def read(self, c, rd):
        route = (rd.number(16), [rd.number() for _ in range(rd.number())]) if rd.number(1) else None
        return route, [rd.number(16) if rd.number(1) else None for _ in c[2]]

    def label(self, c, got):
        start, goal, graph = c
        (route, costs), want = got, dr.all_costs(graph, start)
        if costs != want:
            return "value"
        lowest = want[goal] if goal < len(graph) else None
        if (lowest is None) != (route is None):
            return verdict(lowest, route)
        if route is None:
            return None
        at, total = start, 0
        for p in route[1]:
            steps = [w for t, w in graph[at] if t == p]
            if not steps or p >= len(graph):
                return "bad-route"
            at, total = p, total + min(steps)
        return None if at == goal and total == route[0] == lowest else "bad-route"


class Mend:
    prefix, crates, reference = "ce:iluebbe-coilmend@", [("coilmend", "coilmend/src/lib.rt"), ("driver", "cli/src/main.rs")], "reedsolo, linear algebra over GF(256)"
    OPS = ["times", "generator", "parity", "is_codeword", "fill", "inverse", "mend"]

    def case(self, r):
        op = r.choice(["times", "inverse", "generator"] + 3 * ["parity", "is_codeword", "fill", "mend"] + 4 * ["mend"])
        if op in ("times", "inverse"):
            return op, r.randrange(256), r.randbytes(16)
        if op == "generator":
            return op, r.randrange(256), b""
        count = r.choice([0, 1, 2, 3, 4, 5, 7, 8, 10, 16, 17, r.randint(0, 40)])
        n = min(r.choice([0, 1, 5, 20, 60, 255]), 255 - count)
        message = r.choice([r.randbytes, r.randbytes, bytes])(r.randint(0, n) if r.random() < .8 else n)
        if op == "parity":
            return op, count, message
        word = message + dr.rs_encode(message, count)[len(message):] if message and count else message + bytes(count if not any(message) else 0)
        if r.random() < .02:
            word += bytes(256)
        near = r.choice([0, 1, count // 2, count // 2, count // 2 + 1, count])
        places = r.sample(range(len(word)), min(near, len(word)))
        if op == "fill":
            places = r.sample(range(len(word)), min(len(word), r.choice([0, 1, count, count, count + 1, r.randint(0, count)])))
            word = [None if i in places else x for i, x in enumerate(word)]
            if word and r.random() < .3:
                i = r.randrange(len(word))
                word[i] = None if word[i] is None else word[i] ^ r.randint(1, 255)
            return op, count, word
        return op, count, bytes(x ^ (r.randint(1, 255) if i in places else 0) for i, x in enumerate(word))

    def write(self, c):
        op, n, x = c
        if op == "fill":
            x = b"".join(b"\0\0" if y is None else bytes([1, y]) for y in x)
        return bytes([self.OPS.index(op), n]) + u32(len(x)) + x

    def read(self, c, rd):
        out = rd.block()
        return (out[1:] if out[0] else None) if c[0] in ("fill", "mend") else out

    def label(self, c, got):
        op, n, x = c
        if op == "times":
            want = bytes(dr.gf_times(n, y) for y in x)
        elif op == "inverse":
            return None if len(got) == len(x) and all(dr.gf_times(a, b) == 1 if a else b == 0 for a, b in zip(x, got)) else "value"
        elif op == "generator":
            g = [1]
            for i in range(n):  # times (X - 2^i)
                g = [a ^ dr.gf_mul(b, dr.EXP[i % 255]) for a, b in zip(g + [0], [0] + g)]
            want = bytes(g[1:])
        elif op == "parity":
            return None if len(got) == n and dr.rs_is_codeword(x + got, n) else "value"
        elif op == "is_codeword":
            want = bytes([dr.rs_is_codeword(x, n)])
        else:
            want = dr.rs_mend(x, n) if op == "mend" else dr.rs_fill(x, n)
        return verdict(want, got)


class Png:
    prefix, reference = "ce:image-rt-rattle-png@", "PNG standard in Python, with zlib"
    crates = [(n, str(ZLIB / d / "src/lib.rt")) for n, d in [("format", "format"), ("lemmas", "lemmas"), ("bytes", "bytes"), ("common", "common"), ("blocks", "blocks"),
                                                             ("inflate", "inflate"), ("deflate", "deflate"), ("codec", "variants/faster")]]
    crates += [("checksum", str(build.RATTLE_DIR / "third_party/adler2/checksum/src/lib.rt")), ("zip", str(ZLIB / "zip/src/lib.rt")),
               ("png", "png/src/lib.rt"), ("pngcodec", "pngcodec/src/lib.rt"), ("driver", str(DRIVERS / "png/main.rt"))]

    def case(self, r):
        w, h, bpp = r.choice([1, 2, 3, 5, 9]), r.choice([1, 2, 3, 6]), r.choice([3, 4])
        pixels = r.choice([r.randbytes, bytes, lambda n: b"\xff" * n, lambda n: bytes(r.choice([0, 1, 127, 128, 254, 255]) for _ in range(n))])(w * h * bpp)
        k = r.random()
        if k < .3:
            args = [w, h, bpp, r.randrange(5), r.randrange(11)]
            if r.random() < .2:
                i = r.randrange(5)
                args[i] = r.choice([0, 1, 2, 5, 11, 255] if i > 1 else [0, w + 1, 2**31, 2**32 - 1])
                if i == 2 or args[0] == 0:
                    pixels = r.randbytes(args[0] * h * args[2])
            return "encode", *args, pixels
        rows = pr.filtered(pixels, w * bpp, bpp, [r.randrange(5) for _ in range(h)])
        head = [w, h, 8, {3: 2, 4: 6}[bpp], 0, 0, 0]
        wrong = r.choice(["head", "rows", "zlib", "order"]) if k > .75 else None
        if wrong == "head":
            i = r.randrange(7)
            head[i] = r.choice([0, 2**31, 2**32 - 1, w + 1, h * 2] if i < 2 else [0, 1, 2, 3, 4, 6, 16])
            if 0 in head[:2]:  # rows that fit an empty image, so that only the size is wrong
                rows = bytes(r.randrange(5) for _ in range(head[1] % 64))
        if wrong == "rows":
            rows = r.choice([rows[:-1], rows + b"\0", b"\5" + rows[1:], b"", rows * 2])
        z = zlib.compress(rows, r.randrange(10))
        if r.random() < .2:
            z = (lambda o: o.compress(rows) + o.flush())(zlib.compressobj(9, zlib.DEFLATED, r.randint(9, 15), r.randint(1, 9), r.randrange(5)))
        if wrong == "zlib":
            i = r.randrange(len(z))
            z = r.choice([z[:i], z + b"\0", z + z, z[:i] + bytes([z[i] ^ 1 << r.randrange(8)]) + z[i + 1:]])
        cuts = sorted(r.randrange(len(z) + 1) for _ in range(r.choice([0, 0, 1, 3])))
        cs = [(b"IHDR", struct.pack(">IIBBBBB", *head))] + [(b"IDAT", z[a:b]) for a, b in zip([0] + cuts, cuts + [len(z)])] + [(b"IEND", b"")]
        if wrong == "order":
            i = r.randrange(len(cs))
            change = r.choice(["drop", "twice", "swap", "extra"])
            cs = {"drop": cs[:i] + cs[i + 1:], "twice": cs[:i + 1] + cs[i:], "swap": cs[i:] + cs[:i],
                  "extra": cs[:i] + [(r.choice([b"tEXt", b"gAMA", b"IDAT", b"tRNS"]), b"")] + cs[i:]}[change]
        out = pr.SIGNATURE + b"".join(pr.chunk(*c) for c in cs)
        if .65 < k <= .75:
            i = r.randrange(len(out))
            out = r.choice([out[:i], out[:i] + bytes([out[i] ^ 1 << r.randrange(8)]) + out[i + 1:], out + b"\0"])
        return "decode", out

    def fixed(self):
        return [("decode", p.read_bytes()) for p in sorted(SUITE.glob("*.png"))]

    def write(self, c):
        data = c[1] if c[0] == "decode" else u32(c[1]) + u32(c[2]) + bytes([c[3], c[4], c[5]]) + c[6]
        return bytes([c[0] == "encode"]) + u32(len(data)) + data

    def read(self, c, rd):
        return rd.maybe()

    def label(self, c, got):
        if c[0] == "decode":
            want = pr.decode(c[1])
            if want is None and got is not None and (pr.rows(c[1]) or [False])[-1]:
                return "trailing-zlib"
            return verdict(None if want is None else u32(want[0]) + u32(want[1]) + bytes([want[2]]) + want[3], got)
        w, h, bpp, f, level, pixels = c[1:]
        ok = 0 < w < 2**31 and 0 < h < 2**31 and bpp in (3, 4) and f < 5 and level < 11 and w * h * bpp == len(pixels)
        if not ok or got is None:
            return verdict(True if ok else None, got and True)
        r = pr.rows(got)
        same = r and not r[4] and r[:3] == (w, h, bpp) and r[3] == pr.filtered(pixels, w * bpp, bpp, [f] * h) and len(pr.chunks(got)) == 3
        return None if same else "value"


class Trees:
    """What json_pair doesn't reach in coilson: `==`, `clone`, and the conversions of numbers, which have no contract."""
    prefix, crates, reference = "ce:iluebbe-coilson@", [("coilson", "coilson/src/lib.rt"), ("driver", str(DRIVERS / "coilson/main.rt"))], "Python json, int and float"

    def case(self, r):
        k = r.random()
        if k < .6:
            a = json_pair.text(r, 3)
            b = json_pair.text(r, 3) if r.random() < .2 else a
            if a == b and r.random() < .7:
                old, new = r.choice([(b"true", b"false"), (b"false", b"true"), (b"1", b"2"), (b"1", b"1.0"), (b'"a', b'"b'), (b"a", b"\\u0061"), (b",", b" , "), (b"[", b"[null,"), (b"{", b'{"a":0,'),
                                     (b"null", b"0"), (b"]", b",1]"), (b"}", b',"a":1}'), (b"key", b"kez"), (b"[]", b"{}")])
                at = [i for i in range(len(b)) if b.startswith(old, i)]
                if at:
                    i = r.choice(at)
                    b = b[:i] + new + b[i + len(old):]
            return "equal", a, b
        if k < .8:
            digits = lambda n: str(r.randrange(10 ** r.randint(1, n)))
            near = r.choice([2**63, 2**64, 2**53, 0]) + r.randint(-2, 2)
            t = r.choice([str(near), str(-near), "-" + digits(20), digits(25), f"{digits(18)}.{digits(20)}", f"{digits(3)}.{digits(20)}e{r.randint(-340, 320)}", f"-{digits(17)}E+{digits(2)}",
                          r.choice(["1.7976931348623157e308", "1.7976931348623159e308", "2.2250738585072014e-308", "2.2250738585072011e-308", "4.9e-324", "2.4e-324", "2.5e-324", "-0", "0", "-0.0", "01", "+1", "1.", ".5", "1e", "--1", "", " 1", "NaN", "inf"])])
            return "number", t.encode()
        x = r.choice([lambda: struct.unpack("<d", r.randbytes(8))[0], lambda: r.uniform(-1e6, 1e6), lambda: float(r.randint(-2**60, 2**60)), lambda: r.choice([0.0, -0.0, float("inf"), float("nan"), 5e-324, 1.7976931348623157e308, .1, .3, 1e23, 2.0**-1022])])()
        return "float", struct.pack("<d", x)

    def write(self, c):
        data = u32(len(c[1])) + c[1] + c[2] if c[0] == "equal" else c[1]
        return bytes([["equal", "number", "float"].index(c[0])]) + u32(len(data)) + data

    def read(self, c, rd):
        return rd.maybe()

    def label(self, c, got):
        if c[0] == "equal":
            a, b = map(self.tree, c[1:])
            if a is None or b is None or got is None:
                return verdict(None if a is None or b is None else True, got and True)
            return verdict((a == b, a), (got[0] == 1, self.tree(got[1:])))
        if c[0] == "number":
            t = c[1].decode()
            if not re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?", t):
                return verdict(None, got)
            whole = int(t) if re.fullmatch("-?[0-9]+", t) else None
            put = lambda ok, code, x: b"\1" + struct.pack(code, x) if ok else bytes(9)
            return verdict(put(whole is not None and -2**63 <= whole < 2**63, "<q", whole) + put(whole is not None and t[0] != "-" and whole < 2**64, "<Q", whole) + put(True, "<d", float(t)), got)
        x = struct.unpack("<d", c[1])[0]
        if x != x or abs(x) == float("inf") or got is None:
            return verdict(None if x != x or abs(x) == float("inf") else True, got and True)
        t = got.decode()
        few = lambda s: s.lower().split("e")[0].replace("-", "").replace(".", "").strip("0")
        return None if re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", t) and struct.pack("<d", float(t)) == c[1] and len(few(t)) == len(few(repr(x))) else "value"

    @staticmethod
    def tree(t: bytes):
        """The value in a tuple (so that `null` isn't a refusal), with members in order and repeated names, and each number's text."""
        number = lambda s: ("number", s)  # not through json_ref, which refuses numbers that no float holds
        try:
            v = json.loads(t.decode("utf-8"), object_pairs_hook=lambda ps: ("object", tuple(ps)), parse_int=number, parse_float=number,
                           parse_constant=json_pair.json_ref._reject_constant)
        except ValueError:
            return None
        return None if re.search("[\ud800-\udfff]", json.dumps(v, ensure_ascii=False)) else (v,)


PAIRS = {"coilson-trees": Trees, "sha256sum": Sha256, "sidewinder": Sidewinder, "sidewinder-kernels": Kernels, "coilcsv": Csv, "coildate": Date, "coildiff": Diff, "coilroute": Route, "coilmend": Mend, "rattle-png": Png}


def smaller(x):
    """x with one byte or one element of a list left out, at any depth; tuples keep their length."""
    if isinstance(x, (bytes, list)):
        yield from (x[:i] + x[i + 1:] for i in range(len(x)))
    if isinstance(x, (list, tuple)):
        for i, y in enumerate(x):
            yield from (type(x)([*x[:i], z, *x[i + 1:]]) for z in smaller(y))


class Run:
    def __init__(self, name: str, work: Path):
        self.pair = PAIRS[name]()
        self.entry = entry(self.pair.prefix)
        checkout = corpus.checkout(self.entry)
        self.exe = self.pair.program(checkout, work) if hasattr(self.pair, "program") else build.program(checkout, self.pair.crates, work)

    def labels(self, cs: list[tuple]) -> list[str | None]:
        data = b"".join(map(self.pair.write, cs))
        if self.exe.suffix == ".py":
            r = subprocess.run(sandbox.build(["python3", "-I", f"/work/{self.exe.name}"], self.exe.parent, mem_gib=4), input=data, capture_output=True, timeout=60)
        else:
            r = build.run(self.exe, data, timeout=60)
        if r.returncode != 0:
            raise RuntimeError(f"{self.entry['id']} ended with {r.returncode}: {r.stderr[-300:]!r}")
        rd = Reader(r.stdout)
        out = [self.pair.label(c, self.pair.read(c, rd)) for c in cs]
        assert rd.at == len(r.stdout)
        return out

    def minimize(self, c: tuple, want: str) -> tuple:
        valid = getattr(self.pair, "valid", lambda c: True)
        while True:
            tries = [s for s in smaller(c) if valid(s)]
            better = next((s for s, l in zip(tries, self.labels(tries)) if l == want), None) if tries else None
            if better is None:
                return c
            c = better


def main(argv: list[str]) -> int:
    work, name, n, seed = Path(argv[0]).resolve(), argv[1], int(argv[2]), int(argv[3])
    run = Run(name, work)
    r = random.Random(seed)
    counts, first, kinds = collections.Counter(), {}, collections.Counter()
    fixed = getattr(run.pair, "fixed", list)()
    for at in range(0, n, 5000):
        cs = [run.pair.case(r) for _ in range(min(5000, n - at))] + (fixed if at == 0 else [])
        kinds.update(str(c[0]) if isinstance(c[0], (str, int)) and name != "coilroute" else "case" for c in cs)
        for c, l in zip(cs, run.labels(cs)):
            if l:
                counts[l] += 1
                if len(first.setdefault(l, [])) < 6:
                    first[l].append(c)
    print(json.dumps({"pair": f"{name}↔{run.pair.reference}", "entry": run.entry["id"], "seed": seed, "cases": n, "fixed_cases": len(fixed), "kinds": dict(kinds), "labels": dict(counts),
                      "minimized": {l: sorted({repr(run.minimize(c, l)) for c in v}) for l, v in first.items()}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
