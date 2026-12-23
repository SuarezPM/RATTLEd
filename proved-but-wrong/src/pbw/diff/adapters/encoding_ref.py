"""RFC 4648 (Base64/32/16) and RFC 6238 (TOTP) references (PB-T034); UTF-8 (RFC 3629) for textcheck."""
import base64
import binascii
import hashlib
import hmac
import struct


def b64decode(s: bytes):
    try:
        return "accept", base64.b64decode(s, validate=True)
    except (binascii.Error, ValueError) as e:
        return "reject", str(e)


def b32decode(s: bytes):
    try:
        return "accept", base64.b32decode(s)
    except (binascii.Error, ValueError) as e:
        return "reject", str(e)


def b16decode(s: bytes):
    try:
        return "accept", base64.b16decode(s)
    except (binascii.Error, ValueError) as e:
        return "reject", str(e)


def utf8_valid(b: bytes) -> bool:
    try:
        b.decode("utf-8", "strict")
        return True
    except UnicodeDecodeError:
        return False


def hotp(key: bytes, counter: int, digits: int = 8, algo=hashlib.sha1) -> str:
    mac = hmac.new(key, struct.pack(">Q", counter), algo).digest()
    off = mac[-1] & 0x0F
    code = (struct.unpack(">I", mac[off:off + 4])[0] & 0x7FFFFFFF) % 10 ** digits
    return str(code).zfill(digits)


def totp(key: bytes, t: int, step: int = 30, digits: int = 8, algo=hashlib.sha1) -> str:
    return hotp(key, t // step, digits, algo)


# RFC 4648 §10
RFC4648 = [(b"", b"", b"", b""), (b"f", b"Zg==", b"MY======", b"66"), (b"fo", b"Zm8=", b"MZXQ====", b"666F"),
           (b"foo", b"Zm9v", b"MZXW6===", b"666F6F"), (b"foob", b"Zm9vYg==", b"MZXW6YQ=", b"666F6F62"),
           (b"fooba", b"Zm9vYmE=", b"MZXW6YTB", b"666F6F6261"), (b"foobar", b"Zm9vYmFy", b"MZXW6YTBOI======", b"666F6F626172")]
# RFC 6238 Appendix B (SHA-1 rows)
RFC6238_SHA1 = [(59, "94287082"), (1111111109, "07081804"), (1111111111, "14050471"), (1234567890, "89005924"),
                (2000000000, "69279037"), (20000000000, "65353130")]
RFC6238_KEY = b"12345678901234567890"
