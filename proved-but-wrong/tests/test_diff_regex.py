import re

from pbw.diff import regex


def test_translation_for_go():
    assert regex.for_go(rb"a\s[\s-]\\s\S") == rb"a[\x09-\x0d ][\x09-\x0d -]\\s[^\x09-\x0d ]"


def test_encoding_round_trip_and_same_seed():
    assert regex.cases(50, 7) == regex.cases(50, 7)
    assert regex.encode([(b"a", b"")]) == b"\x01\0\0\0a\0\0\0\0"
    assert regex.decode(b"\x00\x01\x07\x01\0\0\0\x03\0\0\0") == [(0,), (1,), (7, 1, 3)]


def test_literal_patterns_stand_for_themselves():
    for p, _ in regex.cases(200, 1, literals=True):
        plain = re.sub(rb"\\(.)", lambda m: b"\n" if m[1] == b"n" else m[1], p)
        assert re.fullmatch(p, plain)


def test_a_refusal_is_no_disagreement():
    assert not regex.disagree((0,), (5, 0, 1))
    assert regex.disagree((1,), (5, 0, 1)) and regex.disagree((1,), (0,))


GOOD = [rb"", rb"a|b", rb"|", rb"()", rb"(a|)*b+", rb"[a-a]", rb"[-]", rb"[a-]", rb"[\-a]", rb"[^\]]", rb"[\d-]", rb"\.", rb"\D\n", rb"[.*]", b"\xff", rb"-", rb"[\n-\r]", b"(" * 100 + b")" * 100]
BAD = [rb"a**", rb"*", rb"(", rb")", rb"a)", rb"[]", rb"[^]", rb"[b-a]", rb"[a", rb"\x", rb"\a", rb"^", rb"a$", rb"{", rb"]", rb"[-a]", rb"[\d-a]", rb"[\D]", rb"[a-\d]", rb"[[]", rb"[a^]", b"\\", b"(" * 101 + b")" * 101, rb"\ ", rb"(*a)", rb"a|*"]


def test_the_grammar_of_the_readme():
    assert [p for p in GOOD if not regex.accepts(p)] == [] and [p for p in BAD if regex.accepts(p)] == []


def test_refusing_a_pattern_of_the_grammar_is_a_disagreement():
    assert regex.disagree((0,), (5, 0, 1), rb"a|b") and not regex.disagree((0,), (5, 0, 1), rb"^a") and regex.disagree((1,), (1,), rb"[]")
