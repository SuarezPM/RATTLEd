"""References for coilcsv (strict RFC 4180), coildate, coildiff, coilroute, coilmend (PB-T036)."""
import datetime as dt
import re

import networkx as nx
from reedsolo import RSCodec


class CSVError(ValueError):
    pass


def parse_csv(data: str) -> list[list[str]]:
    """Strict RFC 4180: CRLF record separators (a final CRLF optional), fields quoted with DQUOTE, "" escapes.
    TEXTDATA is %x20-21 / %x23-2B / %x2D-7E; quoted fields may also hold COMMA, CR, LF."""
    rows, row, field, i, n = [], [], [], 0, len(data)
    if n == 0:
        return []
    at_start = True
    while i < n:
        c = data[i]
        if at_start and c == '"':
            i += 1
            while True:
                if i >= n:
                    raise CSVError("unterminated quote")
                if data[i] == '"':
                    if i + 1 < n and data[i + 1] == '"':
                        field.append('"')
                        i += 2
                        continue
                    i += 1
                    break
                field.append(data[i])
                i += 1
            if i < n and data[i] not in ",\r":
                raise CSVError(f"text after closing quote at {i}")
            at_start = False
            continue
        if c == ",":
            row.append("".join(field))
            field, at_start = [], True
            i += 1
            continue
        if c == "\r":
            if i + 1 >= n or data[i + 1] != "\n":
                raise CSVError(f"bare CR at {i}")
            row.append("".join(field))
            rows.append(row)
            row, field, at_start = [], [], True
            i += 2
            continue
        if c == "\n" or c == '"':
            raise CSVError(f"bare {'LF' if c == chr(10) else 'quote'} at {i}")
        if not (0x20 <= ord(c) <= 0x7E):
            raise CSVError(f"non-TEXTDATA {ord(c):#x} at {i}")
        field.append(c)
        at_start = False
        i += 1
    if not (data.endswith("\r\n")):
        row.append("".join(field))
        rows.append(row)
    return rows


def days_from_civil(y: int, m: int, d: int) -> int:
    """Proleptic Gregorian day number relative to 1970-01-01 (Python's date covers years 1..9999)."""
    return (dt.date(y, m, d) - dt.date(1970, 1, 1)).days


def edit_distance(a, b) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def apply_script(a, script) -> list:
    """script: list of ("keep"|"del"|"ins", item). Returns the result sequence; checks keeps/dels match a."""
    out, i = [], 0
    for op, item in script:
        if op in ("keep", "del"):
            if i >= len(a) or a[i] != item:
                raise ValueError("script does not match source")
            i += 1
            if op == "keep":
                out.append(item)
        else:
            out.append(item)
    if i != len(a):
        raise ValueError("script leaves source items")
    return out


def shortest(n: int, edges: list[tuple[int, int, int]], src: int, dst: int):
    g = nx.DiGraph()
    g.add_nodes_from(range(n))
    for u, v, w in edges:
        if not g.has_edge(u, v) or g[u][v]["weight"] > w:
            g.add_edge(u, v, weight=w)
    try:
        return nx.dijkstra_path_length(g, src, dst)
    except nx.NetworkXNoPath:
        return None


def rs_encode(msg: bytes, nsym: int) -> bytes:
    return bytes(RSCodec(nsym).encode(msg))


def rs_decode(code: bytes, nsym: int, erase_pos=None):
    try:
        return "ok", bytes(RSCodec(nsym).decode(code, erase_pos=erase_pos)[0])
    except Exception as e:  # reedsolo.ReedSolomonError
        return "fail", type(e).__name__


def csv_records(data: bytes, sep: bytes = b",") -> list[list[bytes]] | None:
    """parse_csv with what coilcsv documents: any separator, a lone LF as a line's end, any byte in a field, and an empty
    line is a record with one empty field. Quotes in a bare field, text after a closing quote and a lone CR stay errors."""
    s = re.escape(sep)
    token = re.compile(rb'(?:"((?:[^"]|"")*)"|([^"\r\n' + s + rb']*))(' + s + rb"|\r?\n|\Z)")
    rows, row, i = [], [], 0
    while i < len(data) or row:
        m = token.match(data, i)
        if not m:
            return None
        row.append(m[2] if m[1] is None else m[1].replace(b'""', b'"'))
        i = m.end()
        if m[3] != sep:
            rows.append(row)
            row = []
    return rows


def date_facts(y: int, m: int, d: int) -> tuple | None:
    """(year, month, day, days after 0000-01-01, ISO weekday, text). Python has no year 0: it is like year 400."""
    try:
        t = dt.date(y or 400, m, d)
    except ValueError:
        return None
    return y, m, d, t.toordinal() + 365 - (0 if y else 146097), t.isoweekday(), f"{y:04}-{m:02}-{d:02}".encode()


def date_of_number(n: int) -> tuple | None:
    if n >= 3652425:  # 10000 years
        return None
    t = dt.date.fromordinal(n - 365 if n >= 366 else n - 365 + 146097)
    return date_facts(t.year if n >= 366 else 0, t.month, t.day)


def changes(a, b) -> int:
    """The least number of removals and insertions (no substitutions), by the table of longest common subsequences."""
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return len(a) + len(b) - 2 * prev[-1]


def all_costs(graph: list[list[tuple[int, int]]], start: int) -> list[int | None]:
    """Bellman and Ford. An edge to a place that doesn't exist leads nowhere."""
    cost = [0 if i == start else None for i in range(len(graph))]
    for _ in graph:
        for i, edges in enumerate(graph):
            for to, c in edges:
                if cost[i] is not None and to < len(graph) and (cost[to] is None or cost[i] + c < cost[to]):
                    cost[to] = cost[i] + c
    return cost


def gf_times(a: int, b: int) -> int:
    """Bytes as polynomials modulo x^8 + x^4 + x^3 + x^2 + 1."""
    r = 0
    for i in range(8):
        r ^= (a << i) * (b >> i & 1)
    for i in range(14, 7, -1):
        r ^= (0x11D << i - 8) * (r >> i & 1)
    return r


EXP = [1]
for _ in range(254):
    EXP.append(gf_times(EXP[-1], 2))
LOG = {x: i for i, x in enumerate(EXP)}


def gf_mul(a: int, b: int) -> int:
    return EXP[(LOG[a] + LOG[b]) % 255] if a and b else 0


def rs_is_codeword(word: bytes, count: int) -> bool:
    for i in range(count):
        v = 0
        for x in word:
            v = gf_mul(v, EXP[i % 255]) ^ x
        if v:
            return False
    return True


def rs_mend(word: bytes, count: int) -> bytes | None:
    """The codeword within count // 2 changes, if there is one; reedsolo finds it, and the definition checks it."""
    if len(word) > 255:
        return None
    if len(word) <= count:  # only the zero word: another codeword differs from it in more than `count` places
        return bytes(len(word)) if sum(map(bool, word)) <= count // 2 else None
    if count < 2:
        return word if rs_is_codeword(word, count) else None
    try:
        out = bytes(RSCodec(count).decode(word)[1])
    except Exception:  # reedsolo.ReedSolomonError, or an index past a locator that isn't one
        return None
    return out if rs_is_codeword(out, count) and sum(x != y for x, y in zip(out, word)) <= count // 2 else None


def rs_fill(word: list[int | None], count: int) -> bytes | None:
    """The codeword with the known bytes: linear equations for the missing ones, by elimination."""
    gaps = [i for i, x in enumerate(word) if x is None]
    if len(word) > 255 or len(gaps) > count:
        return None
    n = len(word)
    rows = []
    for r in range(count):
        s = 0
        for i, x in enumerate(word):
            s ^= gf_mul(x or 0, EXP[r * (n - 1 - i) % 255])
        rows.append([EXP[r * (n - 1 - i) % 255] for i in gaps] + [s])
    for c in range(len(gaps)):
        p = next((k for k in range(c, count) if rows[k][c]), None)
        if p is None:
            return None
        rows[c], rows[p] = rows[p], rows[c]
        inv = EXP[-LOG[rows[c][c]] % 255]
        rows[c] = [gf_mul(inv, x) for x in rows[c]]
        for k in range(count):
            if k != c and rows[k][c]:
                rows[k] = [x ^ gf_mul(rows[k][c], y) for x, y in zip(rows[k], rows[c])]
    if any(r[-1] for r in rows[len(gaps):]):
        return None
    out = list(word)
    for k, i in enumerate(gaps):
        out[i] = rows[k][-1]
    return bytes(out)
