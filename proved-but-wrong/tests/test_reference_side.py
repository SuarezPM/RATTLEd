"""Reference side of the differential pairs (PB-T033…T036): standard vectors must pass."""
import base64
from pathlib import Path

import pytest

from pbw.diff.adapters import crypto_ref, data_ref, encoding_ref, json_ref

SUITE = Path(__file__).resolve().parents[2] / "lab/refdata/JSONTestSuite/test_parsing"
# Python's json accepts these n_ inputs or rejects these y_ inputs; documented reference deviations (none expected after strict wrapper)
KNOWN = set()


def test_jsontestsuite():
    files = sorted(SUITE.glob("[yn]_*.json"))
    assert len(files) == 95 + 188
    wrong = []
    for f in files:
        verdict, _ = json_ref.parse(f.read_bytes())
        want = "accept" if f.name.startswith("y_") else "reject"
        if verdict != want and f.name not in KNOWN:
            wrong.append(f.name)
    assert wrong == [], wrong


def test_rfc4648():
    for raw, b64, b32, b16 in encoding_ref.RFC4648:
        assert base64.b64encode(raw) == b64 and encoding_ref.b64decode(b64) == ("accept", raw)
        assert base64.b32encode(raw) == b32 and encoding_ref.b32decode(b32) == ("accept", raw)
        assert base64.b16encode(raw) == b16 and encoding_ref.b16decode(b16) == ("accept", raw)
    assert encoding_ref.b64decode(b"Zm9v!")[0] == "reject"
    assert encoding_ref.b64decode(b"Zg=")[0] == "reject"


def test_rfc6238():
    for t, code in encoding_ref.RFC6238_SHA1:
        assert encoding_ref.totp(encoding_ref.RFC6238_KEY, t) == code


def test_utf8_kuhn_samples():
    assert encoding_ref.utf8_valid("κόσμε".encode())
    for bad in (b"\xc0\xaf", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\x80", b"\xe0\x80\xaf"):
        assert not encoding_ref.utf8_valid(bad)


def test_crypto_vectors():
    for m, h in crypto_ref.SHA256_VECTORS:
        assert crypto_ref.sha256(m) == h
    k, m, h = crypto_ref.HMAC_VECTOR
    assert crypto_ref.hmac_sha256(k, m) == h
    ikm, salt, info, n, okm = crypto_ref.HKDF_VECTOR
    assert crypto_ref.hkdf_sha256(ikm, salt, info, n).hex() == okm
    c = crypto_ref.chacha20(crypto_ref.CHACHA_KEY, 1, crypto_ref.CHACHA_NONCE, crypto_ref.CHACHA_PLAIN)
    assert c.hex().startswith(crypto_ref.CHACHA_CIPHER_PREFIX)


CSV_OK = [
    ("", []), ("a", [["a"]]), ("a,b", [["a", "b"]]), ("a,b\r\n", [["a", "b"]]), ("a,b\r\nc,d", [["a", "b"], ["c", "d"]]),
    ('"a"', [["a"]]), ('"a,b"', [["a,b"]]), ('"a""b"', [['a"b']]), ('"a\r\nb"', [["a\r\nb"]]), (",", [["", ""]]),
    ('""', [[""]]), ("a,,b", [["a", "", "b"]]), ('"x",y\r\n', [["x", "y"]]), ("a b,c", [["a b", "c"]]),
]
CSV_BAD = ["a\nb", 'a"b', '"a', '"a"b', "a\rb", "é"]


@pytest.mark.parametrize("text,rows", CSV_OK)
def test_csv_ok(text, rows):
    assert data_ref.parse_csv(text) == rows


@pytest.mark.parametrize("text", CSV_BAD)
def test_csv_bad(text):
    with pytest.raises(data_ref.CSVError):
        data_ref.parse_csv(text)


def test_data_refs():
    assert data_ref.days_from_civil(1970, 1, 1) == 0 and data_ref.days_from_civil(2000, 3, 1) == 11017
    assert data_ref.edit_distance("kitten", "sitting") == 3
    assert data_ref.apply_script("ab", [("keep", "a"), ("del", "b"), ("ins", "c")]) == ["a", "c"]
    assert data_ref.shortest(3, [(0, 1, 2), (1, 2, 2), (0, 2, 5)], 0, 2) == 4 and data_ref.shortest(2, [], 0, 1) is None
    code = bytearray(data_ref.rs_encode(b"hello", 4))
    code[0] ^= 0xFF
    code[3] ^= 0x0F
    assert data_ref.rs_decode(bytes(code), 4) == ("ok", b"hello")
