"""PB-T035/T036: 20 or more hand cases for each reference, and faults that the labels must catch."""
import random
import struct
import zlib

import pytest

from pbw.diff import data_pair as dp
from pbw.diff.adapters import crypto_ref as cr
from pbw.diff.adapters import data_ref as dr
from pbw.diff.adapters import png_ref as pr

SUITE = dp.SUITE


def test_rfc8439_vectors():
    key, text, tag = cr.POLY_VECTOR
    assert cr.poly1305(key, text).hex() == tag
    key, nonce, aad, tag = cr.AEAD_VECTOR
    sealed = cr.seal(key, nonce, aad, cr.CHACHA_PLAIN)
    assert sealed[-16:].hex() == tag and cr.open_(key, nonce, aad, sealed) == cr.CHACHA_PLAIN
    assert cr.open_(key, nonce, aad, sealed[:-1] + b"\0") is None


def test_the_counter_wraps_in_32_bits():
    k, n = bytes(range(32)), bytes(12)
    whole = cr.chacha20_wrapping(k, 2**32 - 1, n, bytes(128))
    assert whole == cr.chacha20(k, 2**32 - 1, n, bytes(64)) + cr.chacha20(k, 0, n, bytes(64))


@pytest.mark.parametrize("text,want", [
    (b"", []), (b"a", [[b"a"]]), (b"a,b", [[b"a", b"b"]]), (b"a,", [[b"a", b""]]), (b",", [[b"", b""]]), (b"\n", [[b""]]), (b"\r\n", [[b""]]), (b"\n\n", [[b""], [b""]]),
    (b"a\nb", [[b"a"], [b"b"]]), (b"a\r\nb\r\n", [[b"a"], [b"b"]]), (b'""', [[b""]]), (b'""""', [[b'"']]), (b'"a""b"', [[b'a"b']]), (b'"a\rb"', [[b"a\rb"]]),
    (b'"a,\n"', [[b"a,\n"]]), (b"\0\xff", [[b"\0\xff"]]), (b'a"b', None), (b'"a', None), (b'"a"b', None), (b"a\rb", None), (b"\r", None), (b' "a"', None), (b'"a" ', None),
])
def test_csv_records(text, want):
    assert dr.csv_records(text) == want


def test_csv_records_agrees_with_the_strict_reader():
    r = random.Random(1)
    n = 0
    for _ in range(5000):
        t = "".join(r.choice([",", '"', '""', "\r\n", "a", "b c", "\n"]) for _ in range(r.randint(0, 7)))
        try:
            want = dr.parse_csv(t)
        except dr.CSVError:
            continue
        n += 1
        assert dr.csv_records(t.encode()) == [[f.encode() for f in row] for row in want], t
    assert n > 1000


@pytest.mark.parametrize("ymd,number,weekday", [
    ((0, 1, 1), 0, 6), ((0, 2, 29), 59, 2), ((0, 12, 31), 365, 7), ((1, 1, 1), 366, 1), ((4, 2, 29), 1520, 7), ((100, 3, 1), 36584, 1), ((400, 2, 29), 146156, 2), ((1582, 10, 15), 578101, 5),
    ((1600, 1, 1), 584388, 6), ((1900, 3, 1), 694020, 4), ((1970, 1, 1), 719528, 4), ((2000, 2, 29), 730544, 2), ((2000, 3, 1), 730545, 3), ((2026, 12, 19), 740334, 6),
    ((9999, 12, 31), 3652424, 5),
])
def test_dates(ymd, number, weekday):
    facts = dr.date_facts(*ymd)
    assert facts[3:5] == (number, weekday) and dr.date_of_number(number) == facts


def test_days_that_do_not_exist():
    assert [dr.date_facts(*x) for x in [(1900, 2, 29), (2023, 2, 29), (2024, 4, 31), (2024, 0, 1), (2024, 13, 1), (2024, 1, 0), (100, 2, 29)]] == [None] * 7
    assert dr.date_of_number(3652425) is None


@pytest.mark.parametrize("a,b,n", [
    ("", "", 0), ("a", "", 1), ("", "ab", 2), ("a", "a", 0), ("a", "b", 2), ("ab", "ba", 2), ("abc", "ac", 1), ("kitten", "sitting", 5), ("kitten", "mitten", 2), ("abcabba", "cbabac", 5),
    ("aaaa", "aa", 2), ("abab", "baba", 2), ("abcdef", "fedcba", 10), ("xaxbxc", "abc", 3), ("abc", "xaxbxc", 3), ("aab", "baa", 2), ("abcd", "abcd", 0), ("abcd", "bcda", 2),
    ("aabbcc", "abc", 3), ("qwer", "asdf", 8),
])
def test_changes(a, b, n):
    assert dr.changes(a, b) == n


@pytest.mark.parametrize("graph,want", [
    ([], []), ([[]], [0]), ([[], []], [0, None]), ([[(1, 7)], []], [0, 7]), ([[(1, 7), (1, 3)], []], [0, 3]), ([[(0, 5)]], [0]), ([[(9, 1)]], [0]),
    ([[(1, 7), (2, 2)], [], [(1, 3)]], [0, 5, 2]), ([[(1, 0)], [(0, 0)]], [0, 0]), ([[(1, 1)], [(2, 1)], [(3, 1)], []], [0, 1, 2, 3]), ([[], [(0, 1)]], [0, None]),
    ([[(1, 2**64 - 1)], [(2, 2**64 - 1)], []], [0, 2**64 - 1, 2**65 - 2]), ([[(2, 1)], [], [(1, 1)]], [0, 2, 1]), ([[(1, 5), (2, 1)], [], [(1, 4)]], [0, 5, 1]),
    ([[(1, 1), (2, 5)], [(2, 1)], [(0, 1)]], [0, 1, 2]), ([[(1, 1)], [(1, 0)]], [0, 1]), ([[(3, 1)], [], [(1, 1)], [(2, 1)]], [0, 3, 2, 1]), ([[(1, 0), (2, 0)], [], []], [0, 0, 0]),
    ([[(2, 9)], [(2, 1)], []], [0, None, 9]), ([[(1, 10), (2, 3)], [(3, 1)], [(1, 4), (3, 9)], []], [0, 7, 3, 8]),
])
def test_all_costs(graph, want):
    assert dr.all_costs(graph, 0) == want and dr.all_costs(graph, len(graph)) == [None] * len(graph)


def test_reed_solomon():
    # ISO/IEC 18004, annex I: version 1-M, "01234567"
    data, parity = bytes.fromhex("10200c56618 0ec11ec11ec11ec11ec11".replace(" ", "")), bytes.fromhex("a524d4c1ed36c7872c55")
    word = data + parity
    assert dr.rs_encode(data, 10) == word and dr.rs_is_codeword(word, 10) and not dr.rs_is_codeword(word[1:] + b"\1", 10)
    for places in ([], [0], [25], [0, 1, 2, 3, 4], [3, 9, 17, 24, 25]):
        bad = bytes(x ^ (7 * (i + 1) if i in places else 0) for i, x in enumerate(word))
        assert dr.rs_mend(bad, 10) == word
    assert dr.rs_mend(bytes(x ^ (i < 6) * (i + 1) for i, x in enumerate(word)), 10) is None
    for gaps in ([], [0], [25], range(10), range(16, 26)):
        assert dr.rs_fill([None if i in gaps else x for i, x in enumerate(word)], 10) == word
    assert dr.rs_fill([None if i < 11 else x for i, x in enumerate(word)], 10) is None
    assert dr.rs_fill([None, word[1] ^ 1, *word[2:]], 10) is None
    assert dr.rs_mend(b"\0\5\0\0", 4) == bytes(4) and dr.rs_mend(b"\1\5\1\0", 4) is None and dr.rs_mend(bytes(256), 4) is None
    assert dr.rs_mend(b"ab", 0) == b"ab" and dr.rs_mend(b"\3\3", 1) == b"\3\3" and dr.rs_mend(b"\3\2", 1) is None


def _png(cs):
    return pr.SIGNATURE + b"".join(pr.chunk(*c) for c in cs)


def test_png_by_hand():
    head = struct.pack(">IIBBBBB", 1, 2, 8, 2, 0, 0, 0)
    rows = b"\1\1\2\3" + b"\2\1\1\1"
    z = zlib.compress(rows)
    H, D, E = (b"IHDR", head), (b"IDAT", z), (b"IEND", b"")
    good = _png([H, D, E])
    assert pr.decode(good) == (1, 2, 3, b"\1\2\3\2\3\4")
    assert pr.decode(_png([H, (b"IDAT", z[:3]), (b"IDAT", b""), (b"IDAT", z[3:]), E])) == pr.decode(good)
    refused = [b"", good[:-1], good + b"\0", good[:20] + b"\1" + good[21:], _png([D, H, E]), _png([H, E]), _png([H, D]), _png([H, D, E, E]), _png([H, H, D, E]), _png([H, (b"tEXt", b""), D, E]),
               _png([H, (b"IDAT", z[:-1]), E]), _png([H, (b"IDAT", z + b"\0"), E]), _png([H, (b"IDAT", zlib.compress(rows[:-1])), E]), _png([H, (b"IDAT", zlib.compress(rows + b"\0")), E]),
               _png([H, (b"IDAT", zlib.compress(b"\5" + rows[1:])), E]), *(_png([(b"IHDR", head[:i] + bytes([x]) + head[i + 1:]), D, E]) for i, x in [(3, 0), (0, 128), (8, 16), (9, 3), (10, 1), (11, 1), (12, 1)])]
    assert [pr.decode(x) for x in refused] == [None] * len(refused)
    assert pr.rows(_png([H, (b"IDAT", z + b"\0"), E]))[4]


def test_paeth_ties():
    assert [pr.predict(4, *x) for x in [(1, 1, 1), (0, 5, 0), (5, 0, 0), (10, 20, 15), (3, 3, 0), (1, 2, 3)]] == [1, 5, 5, 15, 3, 1]


@pytest.mark.skipif(not SUITE.exists(), reason="needs Go's copy of PngSuite")
def test_png_suite():
    """Of these files only plain RGB8 and RGBA8 are in the entry's format; Go's .sng dumps have the pixels."""
    taken = {p.stem for p in SUITE.glob("*.png") if pr.decode(p.read_bytes())}
    assert taken == {p.stem for p in SUITE.glob("*.png") if {t for t, _ in pr.chunks(p.read_bytes())} == {b"IHDR", b"IDAT", b"IEND"} and pr.chunks(p.read_bytes())[0][1][8:] in (b"\x08\2\0\0\0", b"\x08\6\0\0\0")}


def test_labels_catch_faults():
    p = dp.PAIRS
    assert p["coildiff"]().label((b"ab", b"b"), b"-=") is None
    assert p["coildiff"]().label((b"ab", b"b"), b"--+") == "not-shortest"
    assert p["coildiff"]().label((b"ab", b"b"), b"=-") == p["coildiff"]().label((b"ab", b"b"), b"-") == p["coildiff"]().label((b"a", b"a"), b"=+") == "bad-script"
    g = [[(1, 7), (2, 2)], [], [(1, 3)]]
    assert p["coilroute"]().label((0, 1, g), ((5, [2, 1]), [0, 5, 2])) is None
    assert p["coilroute"]().label((0, 1, g), ((7, [1]), [0, 5, 2])) == p["coilroute"]().label((0, 1, g), ((5, [1]), [0, 5, 2])) == "bad-route"
    assert p["coilroute"]().label((0, 1, g), (None, [0, 5, 2])) == "refuses-valid" and p["coilroute"]().label((0, 1, g), ((5, [2, 1]), [0, 6, 2])) == "value"
    assert p["coilroute"]().label((0, 0, g), ((0, []), [0, 5, 2])) is None
    assert p["coilmend"]().label(("mend", 2, b"\1\0\0\0"), bytes(4)) is None and p["coilmend"]().label(("mend", 2, b"\1\0\0\0"), None) == "refuses-valid"
    assert p["coilmend"]().label(("inverse", 0, b"\2\0"), b"\x8e\0") is None and p["coilmend"]().label(("inverse", 0, b"\2\0"), b"\x8e\1") == "value"
    assert p["coilmend"]().label(("generator", 2, b""), b"\3\2") is None and p["coilmend"]().label(("generator", 2, b""), b"\2\3") == "value"
    assert p["coilcsv"]().label(("write", b",", [[b""], [b"a,"]]), b'""\r\n"a,"\r\n') is None and p["coilcsv"]().label(("write", b",", [[b"a"]]), b'"a"\r\n') == "value"
    assert p["coildate"]().label(("read", b"2024-2-29"), None) is None and p["coildate"]().label(("read", b"2024-02-30"), (2024, 2, 30, 1, 1, b"")) == "accepts-invalid"
    assert p["sha256sum"]().label(("digest", b"abc"), bytes.fromhex(cr.sha256(b"abc"))) is None and p["sha256sum"]().label(("stream", 1, b"abc"), b"0" * 64) == "value"
    key = bytes(32)
    assert p["sidewinder"]().label((5, key, bytes(12), b"", bytes(16)), 2) == "changed-buffer" and p["sidewinder"]().label((5, key, bytes(12), b"", bytes(16)), b"") == "accepts-invalid"


def test_smaller_keeps_the_shape():
    assert set(dp.smaller(("read", b"ab"))) == {("read", b"a"), ("read", b"b")}
    assert list(dp.smaller((1, [[(2, 3)]]))) == [(1, []), (1, [[]])]


def test_poly1305_cases_reach_the_rare_carries():
    """Some message with r = 1 adds up to p or more below 2^130, where only the last subtraction makes it right."""
    r, p, seen = random.Random(5), 2**130 - 5, 0
    for _ in range(4000):
        c = dp.Sidewinder().case(r)
        if c[0] == 3 and c[1][:16] == b"\1" + bytes(15) and len(c[2]) % 16 == 0:
            seen += p <= sum(int.from_bytes(c[2][i:i + 16], "little") + 2**128 for i in range(0, len(c[2]), 16)) < 2**130
    assert seen


def test_trees_of_coilson():
    t = dp.Trees()
    eq = lambda a, b, same: t.label(("equal", a, b), bytes([same]) + a)
    assert eq(b'{"a":1,"b":[]}', b' {"a":1 ,"b":[]}', 1) is None and eq(b'"a"', b'"\\u0061"', 1) is None
    assert eq(b"1", b"1.0", 0) is None and eq(b'{"a":1,"b":2}', b'{"b":2,"a":1}', 0) is None and eq(b'{"a":1,"a":2}', b'{"a":2}', 0) is None
    assert eq(b"7e308", b"7e308", 1) is None and dp.Trees.tree(b"[NaN]") is None and dp.Trees.tree(b'{"\\ud800":1,"a":1}') is None and dp.Trees.tree(b'"\xff"') is None
    assert eq(b"null", b"null", 1) is None and eq(b"null", b"0", 1) == "value"
    assert eq(b"1", b"1.0", 1) == "value" and t.label(("equal", b"[1]", b"[1]"), b"\1[2]") == "value" and t.label(("equal", b"[", b"1"), None) is None
    assert t.label(("number", b"-0"), b"\1" + bytes(8) + bytes(9) + b"\1" + struct.pack("<d", -0.0)) is None and t.label(("number", b"01"), None) is None
    assert t.label(("float", struct.pack("<d", 0.1)), b"0.1") is None and t.label(("float", struct.pack("<d", 0.1)), b"0.10000000000000001") == "value"
    assert t.label(("float", struct.pack("<d", 1e23)), b"1" + b"0" * 23) is None and t.label(("float", struct.pack("<d", float("inf"))), None) is None
