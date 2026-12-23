import pytest

from pbw.diff import encoding_pair as ep
from pbw.diff.adapters import encoding_ref


def test_rfc4648_vectors():
    for raw, b64, b32, b16 in encoding_ref.RFC4648:
        assert ep.base64_ref(b64) == raw and ep.hex_ref(b16) == raw and ep.hex_ref(b16.lower()) == raw
        assert not raw or ep.base32_ref(b32) == (raw, None)


@pytest.mark.parametrize("op,data,answer,want", [
    (3, b"Zg==", b"f", None), (3, b"Zh==", None, None), (3, b"Zh==", b"f", "accepts-invalid"), (3, b"Zg", None, None),
    (1, b"6G", None, None), (1, b"66", None, "refuses-valid"), (1, b"66", b"g", "value"),
    ("base32", b"my", b"f", None), ("base32", b"M Y-", b"f", None), ("base32", b"MY=", b"f", "pad-count"), ("base32", b"MZ", b"f", "trailing-bits"),
    ("base32", b"A", b"", "accepts-invalid"), ("base32", b"", None, None), ("base32", b"M=Y", None, None),
])
def test_labels(op, data, answer, want):
    assert ep.label(op, data, answer) == want


def test_textcheck_reference():
    r = ep.textcheck_ref(b"ok\r\n\n\xe2\x82a\xff")
    assert (r["lines"], r["empty"], r["max_bytes"], r["lf"], r["crlf"], r["invalid"]) == (3, 1, 4, 1, 1, 2)
    assert r["first"] == {"offset": 5, "line": 3, "byte": 0xE2}
    assert ep.textcheck_ref(b"\xed\xa0\x80")["invalid"] == 3 and ep.textcheck_ref(b"")["lines"] == 0
