"""Inputs for the functions of the 16 crates that have changes. For (crate, function name) `cases(crate, name, head, n)` gives n
cases: (setup statements, call, [what to show]). Every input meets the function's `requires`; Python makes them, never the code under test."""
import random, re

R = random.Random(20261227)
CONST = {"KEY_LEN": 32, "NONCE_LEN": 12, "poly1305::KEY_LEN": 32, "TAG_LEN": 16, "HASH_LEN": 32, "IV_LEN": 12, "HEADER_LEN": 5, "BLOCK_LEN": 64, "BLOCK": 16}
ALIAS = {"Planes": "[u64; 8]", "Hash": "[u8; 32]", "Wide": "[u64; 5]"}
W = {"u8": 8, "u16": 16, "u32": 32, "u64": 64, "u128": 128, "usize": 64}
LENS = [0, 1, 2, 3, 5, 8, 13, 15, 16, 17, 20, 31, 32, 33, 47, 48, 55, 56, 63, 64, 65, 100, 111, 112, 119, 120, 127, 128, 129, 144, 191, 192, 200, 256, 300]


def num(w):
    k = R.randrange(6)
    m = (1 << w) - 1
    return [R.getrandbits(w), R.getrandbits(w), R.getrandbits(R.randrange(1, w + 1)), m - R.randrange(3), 1 << R.randrange(w), R.randrange(4)][k] & m


def arr(w, n, dull=0.15):
    x = R.random()
    if x < dull / 2: return [0] * n
    if x < dull: return [(1 << w) - 1] * n
    return [num(w) if R.random() < 0.2 else R.getrandbits(w) for _ in range(n)]


def lit(xs, t="u8"):
    return "[" + ", ".join(map(str, xs)) + "]" if len(xs) else f"([] as [{t}; 0])"


def bs(n=None):
    return arr(8, R.choice(LENS) if n is None else n)


def sl(xs, t="u8"):
    return "&" + lit(xs, t)


# --- http

TCHAR = b"abcXYZ019!#$%&'*+-.^_`|~"
def pick(alpha, n): return [R.choice(alpha) for _ in range(n)]
NAMES = [b"Host", b"host", b"Content-Length", b"content-length", b"Transfer-Encoding", b"transfer-encoding", b"Accept", b"X-A", b"Cookie", b"Hos", b"content-lengtj"]
def value(name):
    n = bytes(name).lower()
    if n == b"host": return R.choice([b"example.com", b"a:80", b"", b"h:", b"[::1]:8080", b"[::1]", b"a:8x", b"a b", b"x:80:1", b"[1", b"a_b-c.d~", b"h/2", b"[::g]", b"[]", b":80"])
    if n == b"content-length": return R.choice([b"0", b"12", b"007", b"18446744073709551615", b"18446744073709551616", b"99999999999999999999", b"-1", b"+5", b"1 2", b"", b"12,12", b"5", b"1844674407370955162", b"9"])
    if n == b"transfer-encoding": return R.choice([b"chunked", b"Chunked", b"CHUNKED", b"gzip", b"chunke", b"gzip, chunked", b"", b"chunkedd", b"chunked "])
    return bytes(pick(b"abc 019\t~!\"/(){}\x80\xff,;=", R.randrange(12)))
def fields(at, k=None, names=NAMES):
    """k field lines from offset `at`: their bytes and their Line values, computed here."""
    out, lines = b"", []
    for _ in range(R.randrange(5) if k is None else k):
        n = R.choice(names); v = value(n).strip(b" \t"); a, b = R.choice([b"", b" ", b"\t ", b"  "]), R.choice([b"", b"", b" ", b" \t"])
        s = at + len(out)
        vs = s + len(n) + 1 + len(a)
        lines.append((s, s + len(n), vs, vs + len(v)))
        out += n + b":" + a + v + b + b"\r\n"
    return out, lines
def line(l): return "Line { start: %d, name_end: %d, value_start: %d, value_end: %d }" % tuple(l)
def head():
    m = R.choice([b"GET", b"POST", b"OPTIONS", b"P", b"G@T", b""]); t = R.choice([b"/", b"/a?b=c", b"*", b"/\x7f", b"", b"/x y", b"/~u/\xc3\xa9"])
    v = R.choice([b"HTTP/1.1"] * 6 + [b"HTTP/1.0", b"HTTP/2.0", b"HTTP/1.x", b"http/1.1", b"HTTP/1.", b"HTTQ/1.1"])
    f, _ = fields(0)
    if R.random() < .6 and b"ost:" not in f: f = b"Host: example.com\r\n" + f
    return R.choice([b"", b"", b"\r\n", b"\r\n\r\n", b"\n"]) + m + b" " + t + b" " + v + b"\r\n" + f + R.choice([b"\r\n"] * 5 + [b"", b"\n", b"\r"]) + R.choice([b"", b"", b"body", b"GET / "])
def bent(b):
    b = bytearray(b)
    if b and R.random() < .35:
        i = R.randrange(len(b)); k = R.randrange(3)
        if k == 0: b[i] = R.choice([0, 9, 10, 13, 32, 58, 65, 127, 200])
        elif k == 1: del b[i]
        else: b.insert(i, R.choice(b"\r\n :a0"))
    return list(b)
def near():
    """A request that is read, with one thing changed."""
    a, b, c = b"GET", b"/a", b"HTTP/1.1"; f = b"Host: a\r\n"; k = R.randrange(14)
    if k == 0: a = b""
    if k == 1: b = b""
    if k == 2: b = b"a"
    if k == 3: b = b"*"
    if k == 4: c = R.choice([b"HTTP/2.1", b"HTTP/0.1", b"HTTP/1.2", b"HTTP/1.0", b"HTTP/2.0", b"HTTP/1.9"])
    if k == 5: f = R.choice([b"", b"Host: a\r\nHost: b\r\n", b"Host: a b\r\n"])
    if k == 6: f += R.choice([b"Content-Length: 5\r\n", b"Content-Length: x\r\n", b"Transfer-Encoding: chunked\r\n", b"Transfer-Encoding: gzip\r\n", b"Content-Length: 5\r\nTransfer-Encoding: chunked\r\n"])
    s = a + b" " + b + b" " + c + b"\r\n" + f + b"\r\n"
    if k == 7: s = s.replace(b" ", b"\t", 1)
    if k == 8: s = s.replace(b" HTTP", b"\tHTTP", 1)
    if k == 9: s = s.replace(b"\r\n", R.choice([b"\n\r", b"  ", b"\r", b"\n"]), 1)
    if k == 10: s = s[:-R.randrange(1, 4)]
    if k == 11: s += b"body"
    return list(s)
def text(): return R.choice([lambda: bent(head()), lambda: bent(head()), lambda: pick(TCHAR + b" \t\r\n:/09[]()", R.randrange(30)), lambda: pick(b"\r\n", R.randrange(8)) + pick(b"ab", 2)])()


# --- the rest

def mont(m):
    """A value below m, near its ends now and then."""
    return R.choice([lambda: R.randrange(m), lambda: R.randrange(m), lambda: m - 1 - R.randrange(3), lambda: R.randrange(3)])()
def words(x, n=4): return lit([(x >> (64 * i)) & (2**64 - 1) for i in range(n)], "u64")
P256 = 2**256 - 2**224 + 2**192 + 2**96 - 1
N256 = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
def modulus(): return R.choice([P256, N256, R.randrange(2**255, 2**256 - 2**193) | 1, R.randrange(2**100, 2**200) | 1])
def limbs26(top=26): return [R.choice([R.getrandbits(26), R.getrandbits(26), 2**26 - 1, 0, 2**26 - 5]) & (2**top - 1 if i == 4 else 2**26 - 1) for i in range(5)]
def clamped():
    r = R.getrandbits(128) & 0x0ffffffc0ffffffc0ffffffc0fffffff
    return [(r >> (26 * i)) & (2**26 - 1) for i in range(5)]
KEYS = [16, 32]
AES = "crate::aes::Aes::new"


def http(name, n):
    t = text(); at = R.randrange(len(t) + 1); far = R.choice([at, at, len(t), len(t) + R.randrange(3)])
    T = sl(t)
    if name == "blank_start":
        t = R.choice([b"", b"\r\n", b"\r\n\r\n", b"\r", b"\n\n", b"\r\nGET", b"\r\n\r\nG", b"\r\n\r", b"G\r\n"]); return [], f"blank_start({sl(list(t))})", ["r"]
    if name.endswith("_end") and name not in ("find_end",): return [], f"{name}({T}, {at})", ["r"]
    if name == "byte_at": return [], f"byte_at({T}, {far}, {t[at] if at < len(t) and R.random() < .6 else R.randrange(256)})", ["r"]
    if name in ("crlf_at", "http_at", "digit_at", "version_at", "blank_line_from"):
        marks = [i for i in range(len(t)) if bytes(t[i:i + 2]) == b"\r\n"] + [i for i in range(len(t)) if t[i] == 72 or 48 <= t[i] <= 57] + [len(t) - 1 if t else 0, len(t) - 2 if len(t) > 1 else 0]
        if name in ("http_at", "version_at"):
            v = bent(R.choice([b"HTTP/1.1", b"HTTP/1.0", b"HTTP/9.9", b"HTTP/1.", b"HTTP/11", b"HTTP/"])); pre = pick(b"ab ", R.randrange(3)); return [], f"{name}({sl(pre + v + pick(b'1x', R.randrange(2)))}, {len(pre)})", ["r"]
        return [], f"{name}({T}, {R.choice(marks + [far])})", ["r"]
    if name == "trim": return [], f"trim({sl(pick(b' ', R.randrange(3)) + pick(b'ab ' + bytes([9]), R.randrange(6)) + pick(b' ', R.randrange(3)))})", ["r"]
    if name in ("find_end", "cut", "read"):
        if name == "find_end" and R.random() < .5: t = pick(b"\r\n\r\na", R.randrange(12))
        if name == "read" and R.random() < .7: t = near(); return [], f"read({sl(t)}, {R.choice([0, 1, 1, 2, 2, 3, 100, 100])})", ["r"]
        a = {"find_end": R.randrange(len(t) + 3), "cut": R.choice([10000, len(t), max(0, len(t) - R.randrange(6)), R.randrange(60)]), "read": R.choice([10000, 10000, 10000, len(t), max(0, len(t) - R.randrange(9)), 40])}[name]
        return [], f"{name}({sl(t)}, {a})", ["r"]
    pre = b"GET / HTTP/1.1\r\n"; f, ls = fields(len(pre)); full = pre + f + b"\r\n"
    if name in ("field_line", "field_lines"):
        b = bent(full) if name == "field_line" else list(pre) + bent(f + b"\r\n")
        at = R.choice([len(pre)] + [l[0] for l in ls])
        if name == "field_line": return [], f"field_line({sl(b)}, {min(at, len(b))})", ["r"]
        return ["let mut v: Vec<Line> = Vec::new();"], f"field_lines({sl(b)}, {len(pre)}, {R.choice([0, 1, 2, 3, 100])}, {R.choice([10000, len(b), max(0, len(b) - R.randrange(9))])}, &mut v)", ["r", "v"]
    if name == "is_port_part":
        v = list(R.choice([b"a:80", b"a", b"a:", b"a:8x", b"[::1]:80", b":", b"", b"a::1", b"a:0", b"a:9/"])); return [], f"is_port_part({sl(v)}, {R.randrange(len(v) + 1)})", ["r"]
    if name == "is_host_value": return [], f"is_host_value({sl(list(value(b'host')))})", ["r"]
    if name == "ci_eq":
        a = list(R.choice([b"chunked", b"HOST", b"a", b"", b"content-length"])); b = [c ^ 32 if 65 <= c | 32 <= 122 and c not in b"-" and R.random() < .3 else c for c in a]
        if R.random() < .4: b = bent(b) if b else [97]
        k = R.randrange(len(a) + 1) if R.random() < .3 else 0; p = pick(b"xy", R.randrange(3)); low = [c | 32 if 65 <= c <= 90 else c for c in a]
        return [], f"ci_eq({sl(p + b)}, {len(p) + min(k, len(b))}, {len(p) + len(b)}, {sl(low)}, {k})", ["r"]
    if name == "number_from":
        v = list(value(b"content-length")); return [], f"number_from({sl(v)}, {R.randrange(len(v) + 1)}, {len(v)}, {R.choice([0, 0, 1, 1844674407370955161, 1844674407370955162, 2**64 - 1])})", ["r"]
    full = list(full)
    if name in ("is_host_name", "is_coding_name", "is_length_name", "is_chunked_value", "field_number"):
        want = {"is_host_name": NAMES[:2] + [NAMES[9]], "is_coding_name": NAMES[4:6] + [NAMES[0]], "is_length_name": NAMES[2:4] + [NAMES[10]], "is_chunked_value": NAMES[4:6], "field_number": NAMES[2:4]}[name]
        f, ls = fields(len(pre), 2, want if R.random() < .8 else NAMES); full = list(pre + f + b"\r\n")
        return [f"let l = {line(R.choice(ls))};"], f"{name}({sl(full)}, &l)", ["r"]
    if name in ("no_host", "host_rule", "content_length", "coding_state", "framing"):
        want = {"no_host": NAMES[:2] + [NAMES[6]], "host_rule": NAMES[:2] + [NAMES[6]] * 2, "content_length": NAMES[2:4] + [NAMES[6]], "coding_state": NAMES[4:6] + [NAMES[6]], "framing": NAMES[2:6]}[name]
        f, ls = fields(len(pre), None, want if R.random() < .8 else NAMES); full = list(pre + f + b"\r\n")
        ver = f"{R.choice([1, 1, 1, 0, 2])}, {R.choice([0, 1, 1])}, " if name in ("host_rule", "framing") else ""
        F = "&[" + ", ".join(map(line, ls)) + "]" if ls else "&([] as [Line; 0])"
        return [], f"{name}({sl(full)}, {ver}{F})", ["r"]
    if name == "blank_first": return [], f"blank_first({sl(pick(bytes([13, 10, 97]), R.randrange(4)))})", ["r"]


def string(b): return '"' + bytes(b).decode("latin1").replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t") + '".to_string()'
def request():
    hs = []
    for _ in range(R.randrange(5)):
        n = R.choice(NAMES[2:7]); v = value(n).decode("latin1").encode("ascii", "ignore")
        if n.lower() == b"transfer-encoding": v = R.choice([b"chunked", b"gzip, chunked", b"chunked, chunked", b" Chunked ", b",chunked", b"gzip", b"chunked,", b"a,,b", b""])
        hs.append((n, v))
    v = "(%d, %d)" % (R.choice([1, 1, 1, 0]), R.choice([1, 1, 0]))
    H = "vec![" + ", ".join(f"({string(a)}, {string(b)})" for a, b in hs) + "]" if hs else "Vec::new()"
    return f"let q = Request {{ method: {string(b'GET')}, path: {string(b'/')}, query: None, version: {v}, headers: {H} }};"
def framing(name, n):
    items = [pick(b"chunked", R.randrange(4)), list(b"chunked"), list(b"Chunked"), list(b"gzip"), []]
    its = [R.choice(items) for _ in range(R.randrange(4))]
    C = "[" + ", ".join(f"&{lit(i)} as &[u8]" for i in its) + "]" if its else "([] as [&[u8]; 0])"
    if name == "codings_of": return [request()], "codings_of(&q.headers)", ["r"]
    if name == "split_into": return ["let mut v: Vec<&[u8]> = Vec::new();", "v.push(&[1u8, 2u8]);", f"let b = {lit(pick(b' ,ab', R.randrange(9)) + pick(b' ,', R.randrange(3)))};"], "split_into(&b, &mut v)", ["v"]
    if name == "trim_item": return [f"let b = {lit(pick(bytes([32, 9, 97]), R.randrange(7)))};"], "trim_item(&b)", ["r"]
    if name == "all_digits": return [], f"all_digits({sl(pick(b'0129:/a', R.randrange(5)) if R.random() < .6 else pick(b'059', R.randrange(5)))})", ["r"]
    if name in ("has_empty", "first_chunked"): return [f"let c = {C};"], f"{name}(&c)", ["r"]
    if name == "Request::header": return [request()], f"q.header({string(R.choice(NAMES[2:7])).replace('.to_string()', '')})", ["r"]
    return [request()], f"q.{name.split('::')[1]}()", ["r"]


STATES = ["Size", "Blanks", "Extension", "SizeLf", "Data", "DataCr", "DataLf", "TrailerStart", "TrailerName", "TrailerValue", "TrailerLf", "EndLf", "Done"]
def decoder():
    """A state that decoding reaches: within the limits, and `size` counts what is left."""
    s = R.choice(STATES); digits = R.randrange(1, 5) if s != "Size" or R.random() < .7 else 0
    size = R.randrange(1, 40) if digits else 0
    if s == "SizeLf" and R.random() < .4: size = 0
    if s.startswith("Trail") or s in ("EndLf", "Done"): size = 0
    body = bs(R.randrange(4)); mb = R.choice([1000, len(body) + size, len(body) + size + 1, 5000])
    ml = R.choice([1024, 6, 5]); ln = R.choice([digits, ml, ml - 1, digits + 1]); ln = max(digits, min(ln, ml)) if s not in ("DataCr",) else digits + 1
    mt, mf = R.choice([8192, 5]), R.choice([32, 2]); tb = R.choice([0, 1, mt - 1, mt]) if size == 0 else 0; tr = R.choice([0, 1, mf]) if size == 0 else 0
    ex = R.choice([0, 0, 20, 16 * 1024, 16 * 1024 - 1])
    st = f"State::Data({R.randrange(1, size + 1) if size else 1})" if s == "Data" else f"State::{s}"
    return f"let mut d = Decoder {{ state: {st}, size: {size}, digits: {digits}, line: {ln}, excess: {ex}, trailer_bytes: {tb}, trailers: {tr}, limits: Limits {{ max_body: {mb}, max_line: {ml}, max_trailer_bytes: {mt}, max_trailers: {mf} }}, body: {'vec!' + lit(body) if body else 'Vec::new()'} }};"
DSEE = ["r", "d.state", "d.size", "d.digits", "d.line", "d.excess", "d.trailer_bytes", "d.trailers", "d.body"]
FIT = {"Size": b"0aAfF9gG;; \r\r\t", "Blanks": b" \t;\r0\r", "Extension": b"a \r\x00\x7f\r;", "SizeLf": b"\n\n\n\r", "DataCr": b"\r\r\n", "DataLf": b"\n\n\r", "TrailerStart": b"\r\rA~(:", "TrailerName": b"a:: \r(", "TrailerValue": b"\ra\r\x00\t\x7f", "TrailerLf": b"\n\n\r", "EndLf": b"\n\n\r"}
def chunked(name, n):
    if name == "Decoder::step" and R.random() < .8:
        d = decoder(); return [d], f"d.step({R.choice(FIT.get(re.search(r'State::([A-Za-z]+)', d)[1], b'a'))})", DSEE
    if name == "Decoder::step": return [decoder()], f"d.step({R.choice(list(b'0aAfF9gG;; ' + bytes([13, 13, 13, 10, 10, 10, 9, 0, 127, 31, 200]) + b':xX~('))})", DSEE
    if R.random() < .4: return [decoder()], f"d.feed({sl(pick(bytes([13, 10, 13, 10]) + b'a0;:x', R.randrange(8)))})", DSEE
    b = b""
    for _ in range(R.randrange(3)):
        k = R.randrange(1, 20); b += b"%x" % k + R.choice([b"", b" ", b";a=b", b" ;x"]) + b"\r\n" + bytes(pick(b"xyz\r\n", k)) + b"\r\n"
    b += b"0\r\n" + R.choice([b"", b"A: b\r\n", b"A:b\r\nC:\r\n"]) + b"\r\n" + R.choice([b"", b"GET"])
    return [f"let mut d = Decoder::new(Limits::new({R.choice([1000, 10])}));"], f"d.feed({sl(bent(b))})", DSEE


H0 = "H256"
def sha(name, n):
    if name == "pad":
        b = R.choice([64, 64, 128, 128, 16, 5]); return [], f"pad({sl(bs())}, {b}, {num(128)}, {min(b, R.choice([8, 16, 16, 3]))})", ["r"]
    if name == "compress256": return [f"let mut h = {lit(arr(32, 8), 'u32')};"], f"compress256(&mut h, {sl(bs(64))})", ["h"]
    if name == "finish256": return [], f"finish256({lit(arr(32, 8))}, {sl(bs())}, {num(128)})", ["r"]
    if name == "sha256": return [], f"sha256({sl(bs())})", ["r"]
    if name == "Sha256::finish": return ["let mut s = Sha256::new();", f"s.update({sl(bs())});"], "s.finish()", ["r"]
    b = bs(R.choice([0, 1, 32, 55, 56, 60, 63])); S = f"let mut s = Sha256 {{ state: H256, buf: {'vec!' + lit(b) if b else 'Vec::new()'}, len: {len(b)} }};"
    if name == "Sha256::update": return [S], f"s.update({sl(bs())})", ["s.state", "s.buf", "s.len"]
    return [S], "s.finish()", ["r"]
def sha512(name, n):
    if name == "compress512": return [f"let mut h = {lit(arr(64, 8), 'u64')};"], f"compress512(&mut h, {sl(bs(128))})", ["h"]
    if name in ("sha512", "sha384"): return [], f"{name}({sl(bs())})", ["r"]
    if name == "hash512": return [], f"hash512({lit(arr(64, 8))}, {sl(bs())})", ["r"]
    if name == "State512::finish": return ["let mut s = State512::new(H512);", f"s.update({sl(bs())});"], "s.finish()", ["r"]
    k = R.choice([0, 1, 64, 111, 112, 119, 127]); b = bs(k) + [0] * (128 - k)
    if R.random() < .4: b = bs(k) + bs(128 - k)
    ini = "H384" if "384" in name else "H512"; S = f"State512 {{ state: {ini}, buf: {lit(b)}, used: {k}, len: {k} }}"
    if name.startswith("State512"): S = f"let mut s = {S};"; see = ["s.state", "&s.buf[..s.used]", "s.used", "s.len"]
    else: S = f"let mut s = {name.split('::')[0]}({S});"; see = ["s.0.state", "&s.0.buf[..s.0.used]", "s.0.used", "s.0.len"]
    return ([S], f"s.update({sl(bs())})", see) if name.endswith("update") else ([S], "s.finish()", ["r"])
def hmac(name, n):
    k = bs(); K = f"HmacSha256::new({sl(k)})"; see = []
    if name == "HmacSha256::new": return [], f"{K}.finish()", ["r"]
    if name == "HmacSha256::update": return [f"let mut m = {K};"], f"m.update({sl(bs())})", ["m.finish()"]
    if name == "HmacSha256::finish": return [f"let mut m = {K};", f"m.inner.update({sl(bs())});"], "m.finish()", ["r"]
    return [], f"hmac_sha256({sl(k)}, {sl(bs())})", ["r"]
def hkdf(name, n):
    out = bs(R.choice([0, 1, 31, 32, 33, 64, 65, 100, 8160, 8161] if n % 5 == 0 else [0, 1, 31, 32, 33, 64, 100])); O = f"let mut o = {lit(out)};"
    if name == "extract": return [], f"extract({sl(bs())}, {sl(bs())})", ["r"]
    if name == "expand": return [O], f"expand({sl(bs(R.choice([31, 32, 32, 32, 33, 64, 0])))}, {sl(bs())}, &mut o)", ["r", "o"]
    lab, ctx = sl(bs(R.choice([0, 1, 4, 12, 248, 249, 250, 255]))), sl(bs(R.choice([0, 1, 32, 254, 255, 256])))
    if name == "hkdf_label": return [], f"hkdf_label({lab}, {ctx}, {R.choice([0, 1, 32, 255, 256, 8160, 8161, 65535, 65536])})", ["r"]
    return [O], f"expand_label({sl(bs(R.choice([32, 32, 32, 31, 48])))}, {lab}, {ctx}, &mut o)", ["r", "o"]
def pbkdf2(name, n):
    return [f"let mut o = {lit(bs(R.choice([0, 1, 31, 32, 33, 64, 70])))};"], f"pbkdf2_sha256({sl(bs())}, {sl(bs())}, {R.choice([0, 1, 2, 3, 5])}, &mut o)", ["r", "o"]


def aead(name, n):
    K, N, A = sl(bs(32)), sl(bs(12)), sl(bs())
    if name == "check_length": m = 64 * (2**32 - 1); return [], f"check_length({R.choice([0, m, m + 1, m - 1, m + 63, m + 64, 2**64 - 1, num(64)])})", ["r"]
    if name == "poly1305_key": return [], f"poly1305_key({K}, {N})", ["r"]
    if name == "tag": return [], f"tag({K}, {N}, {A}, {sl(bs())})", ["r"]
    if name == "seal": return [], f"seal({K}, {N}, {A}, {sl(bs())})", ["r"]
    if name == "seal_in_place": return [f"let mut b = {vec(bs())};"], f"seal_in_place({K}, {N}, {A}, &mut b)", ["r", "b"]
    if name == "eq":
        a = bs(R.choice([0, 1, 3, 16])); b = list(a)
        if b and R.random() < .5: b[R.choice([0, len(b) - 1, R.randrange(len(b))])] ^= 1 << R.randrange(8)
        if R.random() < .2: b = b[:-1] if R.random() < .5 else b + [0]
        return [], f"eq({sl(a)}, {sl(b)})", ["r"]
    good = chacha_seal(K, N, A)
    if name == "open_in_place": return [good], f"open_in_place({K}, {N}, {A}, &mut b)", ["r", "b"]
    return [good], f"open({K}, {N}, {A}, &b)", ["r"]
def vec(b): return "vec!" + lit(b) if b else "Vec::<u8>::new()"
def harm(): return R.choice(["", "", "let k = b.len(); b[k - 1] ^= 1;", "b[0] ^= 128;", "b.push(0);", "b.truncate(15);", "b.truncate(16);", "b.clear();"])
def chacha_seal(K, N, A):
    return f"let mut b = match seal({K}, {N}, {A}, {sl(bs())}) {{ Ok(b) => b, Err(_) => Vec::new() }}; {harm()}"
def chacha(name, n):
    K, N = sl(bs(32)), sl(bs(12))
    if name == "quarter_round": a, b, c, d = R.sample(range(16), 4); return [f"let mut s = {lit(arr(32, 16))};"], f"quarter_round(&mut s, {a}, {b}, {c}, {d})", ["s"]
    if name == "twenty_rounds": return [f"let mut s = {lit(arr(32, 16))};"], "twenty_rounds(&mut s)", ["s"]
    if name == "word": return [], f"word({sl(bs(4))})", ["r"]
    if name == "block": return [], f"block({K}, {num(32)}, {N})", ["r"]
    c = R.choice([0, 1, 2**32 - 1, 2**32 - 2, 2**32 - 3, num(32)])
    if name == "fits": left = (2**32 - c) * 64; return [], f"fits({c}, {R.choice([0, 1, 64, 65, left, left + 1, left - 1, left + 64, 2**64 - 1, 2**64 - 63])})", ["r"]
    return [f"let mut d = {vec(bs())};"], f"apply({K}, {c}, {N}, &mut d)", ["r", "d"]


def poly(name, n):
    r, h = clamped(), limbs26(); L = lambda x: lit(x, "u64")
    if name == "limbs": return [], f"limbs({num(128)})", ["r"]
    if name == "mul": return [], f"mul(&{L([x + R.choice([0, 0, 2**26]) for x in h])}, &{L(r)})", ["r"]
    if name == "carry": return [f"let mut h = {L([R.choice([R.getrandbits(26), R.getrandbits(40), R.getrandbits(58), 2**26, 2**26 - 1, 2**52 - 1]) for _ in range(5)])};"], "carry(&mut h)", ["h"]
    p = 2**130 - 5; v = R.choice([p, p - 1, p + 1, 2**130 - 1, 0, R.randrange(2**130), p + 4]); near = [(v >> (26 * i)) & (2**26 - 1) for i in range(5)]
    if name == "freeze": return [], f"freeze({L(near)})", ["r"]
    if name == "mac": return [], f"mac({sl(bs(32))}, {sl(bs())})", ["r"]
    see = ["m.r", "m.s", "m.h", "&m.buf[..m.used]", "m.used"]
    if name == "Poly1305::new": return [], f"Poly1305::new({sl(bs(32))})", ["r.r", "r.s", "r.used", "r.finish()"]
    if name in ("Poly1305::update", "Poly1305::pad_to_block"):
        k = R.choice([0, 1, 15, 8]); S = [f"let mut m = Poly1305::new({sl(bs(32))});", f"m.used = {k}; m.buf = {lit(bs(16))};"]
        return S, f"m.update({sl(bs())})" if name.endswith("update") else "m.pad_to_block()", ["m.used", "m.finish()"]
    if name == "Poly1305::finish": return [f"let mut m = Poly1305::new({sl(bs(32))});", f"m.update({sl(bs())});"], "m.finish()", ["r"]
    k = R.choice([0, 0, 1, 15, 8]) if name != "Poly1305::block" else 0
    S = f"let mut m = Poly1305 {{ r: {L(r)}, s: {num(128)}, h: {L(R.choice([h, near]))}, buf: {lit(bs(16))}, used: {k} }};"
    if name == "Poly1305::block": return [S], f"m.block({sl(bs(16))}, {R.choice(['BLOCK_BIT', 'BLOCK_BIT', '0'])})", see
    if name == "Poly1305::update": return [S], f"m.update({sl(bs())})", see
    if name == "Poly1305::pad_to_block": return [S], "m.pad_to_block()", see
    return [S], "m.finish()", ["r"]
def montgomery(name, n):
    m = modulus(); a, b = mont(m), mont(m); A, B, M = f"&{words(a)}", f"&{words(b)}", f"&{words(m)}"; any4 = lambda: "&" + lit(arr(64, 4), "u64")
    n0 = (-pow(m, -1, 2**64)) % 2**64
    if name in ("mac",): return [], f"mac({num(64)}, {num(64)}, {num(64)}, {num(64)})", ["r"]
    if name == "adc": return [], f"adc({num(64)}, {num(64)}, {R.choice([0, 1, num(64)])})", ["r"]
    if name == "sbb": return [], f"sbb({num(64)}, {num(64)}, {R.randrange(2)})", ["r"]
    if name in ("add_raw", "sub_raw"): return [], f"{name}({any4()}, {any4()})", ["r"]
    if name == "select": return [], f"select({R.choice([0, 2**64 - 1])}, {any4()}, {any4()})", ["r"]
    if name == "final_subtract": x = R.choice([a + b, m, m - 1, m + 1, 2 * m - 1, 0]); return [], f"final_subtract(&{words(x % 2**256)}, {x >> 256}, {M})", ["r"]
    if name in ("add", "sub"):
        if R.random() < .2: b = (m - a) % m; B = f"&{words(b)}"
        return [], f"{name}({A}, {B}, {M})", ["r"]
    if name == "round": t = R.choice([R.randrange(2 * m), 2 * m - 1, 0]); m = m if m < 2**256 - 2**192 else P256; return [], f"round(&{words(t, 5)}, {A}, {num(64)}, {M}, {n0})", ["r"]
    m = m if m < 2**256 - 2**192 else P256
    return [], f"mul({A}, {any4() if R.random() < .3 else B}, {M}, {n0})", ["r"]


def aes(name, n):
    q = f"let mut q = {lit(arr(64, 8, .05), 'u64')};"; key = bs(R.choice(KEYS)); Q = f"&{lit(arr(64, 8), 'u64')}"
    if name in ("sub_bytes", "shift_rows", "mix_columns"): return [q], f"{name}(&mut q)", ["q"]
    if name.startswith("rotate") or name == "transpose8": return [], f"{name}({num(64)})", ["r"]
    if name == "to_planes": return [], f"from_planes(&to_planes({sl(bs(64))}))", ["r"]
    if name == "from_planes": return [], f"from_planes({Q})", ["r"]
    if name == "add_round_key": return [q], f"add_round_key(&mut q, {Q})", ["q"]
    if name == "cipher_planes": return [q, "let ks = [" + ", ".join(lit(arr(64, 8), "u64") for _ in range(15)) + "];"], f"cipher_planes({R.choice([1, 2, 10, 14, 13])}, &ks, &mut q)", ["q"]
    if name == "sub_word": return [], f"sub_word({lit(bs(4))})", ["r"]
    if name == "rcon": return [], f"rcon({R.randrange(1, 11)})", ["r"]
    if name == "xor4": return [], f"xor4({lit(bs(4))}, {lit(bs(4))})", ["r"]
    if name == "schedule_temp": nk = R.choice([4, 8]); return [], f"schedule_temp({lit(bs(4))}, {R.randrange(nk, 4 * (nk + 7))}, {nk})", ["r"]
    if name == "expand_key": k = len(key); return [], f"expand_key({sl(key)})", [f"&r[..{176 if k == 16 else 240}]"]
    if name == "Aes::new": return [], f"Aes::new({sl(key)})", [f"r.encrypt_block({sl(bs(16))})", f"r.encrypt_block({sl(bs(16))})"]
    S = f"let a = Aes::new({sl(key)});"
    if name.endswith("encrypt_blocks"): return [S], (f"<Aes as BlockCipher>::encrypt_blocks(&a, {sl(bs(64))})" if "for" in name else f"a.encrypt_blocks({sl(bs(64))})"), ["r"]
    return [S], (f"<Aes as BlockCipher>::encrypt_block(&a, {sl(bs(16))})" if "for" in name else f"a.encrypt_block({sl(bs(16))})"), ["r"]
def ghash(name, n):
    w2 = lambda: lit(arr(64, 2), "u64")
    if name == "reverse_bits": return [], f"reverse_bits({num(64)})", ["r"]
    if name in ("clmul_low", "clmul"): return [], f"{name}({num(64)}, {num(64)})", ["r"]
    if name == "mul": return [], f"mul({w2()}, {w2()})", ["r"]
    if name == "load": return [], f"load({sl(bs(16))})", ["r"]
    if name == "store": return [], f"store({w2()})", ["r"]
    if name == "ghash_of": return [], f"ghash_of({sl(bs(16))}, {sl(bs())}, {sl(bs())})", ["r"]
    S = f"let mut g = GHash {{ h: {w2()}, y: {w2()} }};"
    if name == "GHash::update_block": return [S], f"g.update_block({sl(bs(16))})", ["g.y"]
    if name == "GHash::update_padded": return [S], f"g.update_padded({sl(bs())})", ["g.y"]
    if name == "GHash::finish":
        a, c = bs(), bs(); return [f"let mut g = GHash::new({sl(bs(16))});", f"g.update_padded({sl(a)});", f"g.update_padded({sl(c)});"], f"g.finish({len(a)}, {len(c)})", ["r"]
def gcm(name, n):
    """In the crate `aes`, whose cipher keeps the trait's contract."""
    if name == "counter_block": return [], f"gcm::gcm::counter_block({sl(bs(12))}, {num(32)})", ["r"]
    if name == "counter_blocks": return [], f"gcm::gcm::counter_blocks({sl(bs(12))}, {R.choice([num(32), 2**32 - 1, 2**32 - 2, 2**32 - 3, 2**32 - 4])})", ["r"]
    S = f"let g = gcm::gcm::Gcm::new(Aes::new({sl(bs(R.choice(KEYS)))}));"; N, A = sl(bs(12)), sl(bs()); f = name.split("::")[1]
    if f == "apply_keystream": return [S, f"let mut d = {vec(bs())};"], f"g.apply_keystream({N}, &mut d)", ["d"]
    if f == "tag": return [S], f"g.tag({N}, {A}, {sl(bs())})", ["r"]
    if f == "check_lengths": m = 2**36 - 32; return [], f"gcm::gcm::Gcm::<Aes>::check_lengths({A}, {R.choice([0, m, m + 1, m - 1, 2**64 - 1, num(64)])})", ["r"]
    b = f"let mut b = {vec(bs())};"
    if f == "seal_in_place": return [S, b], f"g.seal_in_place({N}, {A}, &mut b)", ["r", "b"]
    return [S, b, f"let _ = g.seal_in_place({N}, {A}, &mut b); {harm()}"], f"g.open_in_place({N}, {A}, &mut b)", ["r", "b"]
def aesgcm(name, n):
    T, f = name.split("::"); S = f"let g = {T}::new({sl(bs(16 if '128' in T else 32))});"; N, A = sl(bs(12)), sl(bs())
    if f == "seal": return [S], f"g.seal({N}, {A}, {sl(bs())})", ["r"]
    b = f"let mut b = {vec(bs())};"
    if f == "seal_in_place": return [S, b], f"g.seal_in_place({N}, {A}, &mut b)", ["r", "b"]
    s = f"let _ = g.seal_in_place({N}, {A}, &mut b); {harm()}"
    return ([S, b, s], f"g.open_in_place({N}, {A}, &mut b)", ["r", "b"]) if f == "open_in_place" else ([S, b, s], f"g.open({N}, {A}, &b)", ["r"])


def tls(name, n):
    ty = R.choice(["Alert", "Handshake", "ApplicationData", "ApplicationData", "ChangeCipherSpec"]); H = lit(bs(32)); C = lambda k=None: vec(bs(k))
    if name == "ContentType::from_u8": return [], f"ContentType::from_u8({R.choice([19, 20, 21, 22, 23, 24, 0, 255])})", ["r"]
    if name == "nonce": return [], f"nonce({sl(bs(12))}, {num(64)})", ["r"]
    if name == "header": return [], f"header({lit(bs(2))}, {R.choice([0, 255, 256, 16640, 65535, R.randrange(65536)])})", ["r"]
    if name == "inner_plaintext": k = R.choice(LENS); return [], f"inner_plaintext({sl(bs(k))}, {R.randrange(256)}, {R.choice([0, 1, 5, 16384 - k])})", ["r"]
    if name == "last_nonzero": return [], f"last_nonzero({sl(R.choice([[], [0], bs(5) + [0] * R.randrange(4), [0, 0], [1], bs()]))})", ["r"]
    if name == "split_inner": return [], f"split_inner({vec(bs(R.randrange(6)) + [R.choice([20, 21, 22, 23, 24, 0])] + [0] * R.randrange(4))})", ["r"]
    K, I = lit(bs(32)), lit(bs(12)); nx = R.choice(["Some(0)", "Some(5)", "Some(18446744073709551615)", "None", f"Some({num(64)})"]); fl = R.choice(["false"] * 5 + ["true"])
    SL = f"let mut s = Sealer {{ key: {K}, iv: {I}, next: {nx} }};"; OP = f"let mut o = Opener {{ key: {K}, iv: {I}, next: {nx}, failed: {fl} }};"
    if name == "Sealer::seal_into": return [SL, f"let mut v = {C()};"], f"s.seal_into({lit([3, 3])}, &mut v)", ["r", "s.next"]
    if name == "Sealer::seal": big = n % 8 == 0; return [SL], f"s.seal(ContentType::{ty}, {sl(bs(R.choice([0, 1, 5, 100])))}, {R.choice([0, 1, 3, 16283, 16284, 16383, 16384, 16379] if big else [0, 1, 3])})", ["r", "s.next"]
    if name.endswith("rekey"): return [SL.replace("mut s", "mut x") if "Sealer" in name else OP.replace("mut o", "mut x"), f"let t = TrafficSecret({H});"], "x.rekey(&t)", ["x.key", "x.iv", "x.next"]
    if name.startswith("Opener"):
        nn = nx if nx != "None" else "Some(3)"; inner = R.choice([bs(R.choice([0, 1, 5, 40])) + [R.choice([21, 22, 23, 20, 9])] + [0] * R.randrange(4), [0, 0], [23]])
        good = f"let mut w = Sealer {{ key: {K}, iv: {I}, next: {nn} }}; let mut v = {vec(inner)}; let mut b = match w.seal_into([3, 3], &mut v) {{ Ok(b) => b, Err(_) => vec![23, 3, 3, 0, 0] }}; {R.choice(['', '', '', 'let k = b.len(); b[k - 1] ^= 1;', 'b[0] = 22;', 'b[4] ^= 1;', 'b.truncate(4);', 'b.push(0);', 'b.truncate(5);', 'b[3] = 70;', 'b[1] = 2;'])}"
        see = ["o.next", "o.failed"]
        if name == "Opener::open_body": return [OP, good.replace("b.truncate(4);", "")], "o.open_body(&b[..5], &b[5..])", ["r"] + see
        return [OP, good], f"o.{name.split('::')[1]}(&b)", ["r"] + see
    hh = sl(bs(32))
    if name == "expand": return [f"let mut o = {lit(bs(R.choice([12, 32, 1])))};"], f"expand({hh}, {sl(list(R.choice([b'key', b'iv', b'finished', b'c hs traffic'])))}, {sl(bs(R.choice([0, 32])))}, &mut o)", ["o"]
    if name == "derive_secret": return [], f"derive_secret({hh}, {sl(list(b'derived'))}, {hh})", ["r"]
    if name == "extract": return [], f"extract({hh}, {sl(bs())})", ["r"]
    T, f = name.split("::"); S = f"let t = {T}({H});"
    return [S], {"into_handshake": f"t.into_handshake({sl(bs())})", "into_main": "t.into_main()"}.get(f, f"t.{f}({hh if 'traffic' in f else ''})"), ["r.key", "r.iv"] if f == "keys" else ["r.0"]


def scalar(name, head):
    return [], f"{name}({', '.join(str(num(W[t])) for t in re.findall(r': (u8|u16|u32|u64|u128|usize)', head.split('->')[0]))})", ["r"]


MAKERS = {"http": http, "http/framing": framing, "http/chunked": chunked, "crypto": sha, "crypto/sha512": sha512, "crypto/hmac": hmac, "crypto/hkdf": hkdf, "crypto/pbkdf2": pbkdf2, "crypto/aead": aead,
          "crypto/chacha20": chacha, "crypto/poly1305": poly, "crypto/mont": montgomery, "crypto/aes": aes, "crypto/aesgcm": aesgcm, "crypto/tls": tls}


def cases(crate, name, head, n):
    R.seed(f"20261227 {crate} {name}")
    if re.fullmatch(r"fn \w+\(b: u8\) -> \w+", head):  # all there are
        return [([], f"{name}({b})", ["r"]) for b in range(256)]
    if crate == "crypto/gcm":
        f = gcm if name.startswith("Gcm") or name.startswith("counter") else ghash
    else:
        f = MAKERS[crate]
    out, seen = [], set()
    for i in range(4 * n):
        c = f(name, i) or scalar(name, head)
        if str(c) not in seen and len(out) < n:
            seen.add(str(c)); out.append(c)
    return out


if __name__ == "__main__":
    import json
    for r in json.load(open("fns.json")):
        c = cases(r["crate"], r["name"], r["head"], 3)
        assert c and all(x[1] for x in c), r["name"]
    print("ok")
