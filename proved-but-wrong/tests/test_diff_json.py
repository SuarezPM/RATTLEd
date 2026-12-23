import pytest

from pbw.diff import json_pair as jp


@pytest.mark.parametrize("text,answer,want", [
    (b'{"a": [1, true]}', b'{"a":[1,true]}', None),
    (b"[1.0]", b"[1]", None),
    (b"[1]", b"[true]", "value"),
    (b'{"a":1,"a":2}', b'{"a":2}', None),
    (b"[01]", None, None),
    (b"[01]", b"[1]", "accepts-invalid"),
    (b"[1]", None, "refuses-valid"),
    (b"9007199254740993", b"9007199254740992", "precision"),
    (b"1e400", None, "range"),
    (b'"\\ud800"', b'"?"', "accepts-invalid"),
    (b"[1]", b"\xffthe program ended with -4", "value"),
])
def test_labels(text, answer, want):
    assert jp.label(text, answer) == want


def test_round_trip_and_same_seed():
    assert jp.cases(40, 3) == jp.cases(40, 3)
    assert jp.decode(b"\0\1\2\0\0\0[]") == [None, b"[]"]


def test_the_reference_sees_a_lone_surrogate_that_a_later_key_hides():
    assert jp.json_ref.parse(b'{"a":"\\ud800","a":[]}')[0] == "reject"
    assert jp.json_ref.parse(b'{"a":{"b":1e400},"a":1}')[0] == "reject"
    assert jp.json_ref.parse(b'{"a":"\\ud834\\udd1e","a":[]}')[0] == "accept"
