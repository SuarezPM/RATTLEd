"""FIPS 180-4, FIPS 198-1 / RFC 4231, RFC 5869 and RFC 8439 references (PB-T035)."""
import hashlib
import hmac

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import poly1305 as _poly
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305


def sha256(m: bytes) -> str:
    return hashlib.sha256(m).hexdigest()


def hmac_sha256(k: bytes, m: bytes) -> str:
    return hmac.new(k, m, hashlib.sha256).hexdigest()


def hkdf_sha256(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    prk = hmac.new(salt or b"\x00" * 32, ikm, hashlib.sha256).digest()
    out, t, i = b"", b"", 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        out += t
        i += 1
    return out[:length]


def chacha20(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    full_nonce = counter.to_bytes(4, "little") + nonce  # cryptography takes the 16-byte counter||nonce block
    return Cipher(algorithms.ChaCha20(key, full_nonce), mode=None).encryptor().update(data)


def chacha20_wrapping(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    """RFC 8439 §2.3: the counter has 32 bits. OpenSSL carries it into the nonce, so start again where it wraps."""
    cut = 64 * (2**32 - counter)
    return chacha20(key, counter, nonce, data[:cut]) + (chacha20(key, 0, nonce, data[cut:]) if len(data) > cut else b"")


def poly1305(key: bytes, m: bytes) -> bytes:
    return _poly.Poly1305.generate_tag(key, m)


def seal(key: bytes, nonce: bytes, aad: bytes, text: bytes) -> bytes:
    return ChaCha20Poly1305(key).encrypt(nonce, text, aad)


def open_(key: bytes, nonce: bytes, aad: bytes, sealed: bytes) -> bytes | None:
    try:
        return ChaCha20Poly1305(key).decrypt(nonce, sealed, aad)
    except InvalidTag:
        return None


SHA256_VECTORS = [(b"abc", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"),
                  (b"", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
                  (b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq", "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1")]
# RFC 4231 test case 2
HMAC_VECTOR = (b"Jefe", b"what do ya want for nothing?", "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843")
# RFC 5869 test case 1
HKDF_VECTOR = (bytes.fromhex("0b" * 22), bytes.fromhex("000102030405060708090a0b0c"), bytes.fromhex("f0f1f2f3f4f5f6f7f8f9"), 42,
               "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865")
# RFC 8439 §2.4.2
CHACHA_KEY = bytes(range(32))
CHACHA_NONCE = bytes.fromhex("000000000000004a00000000")
CHACHA_PLAIN = (b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen would be it.")
CHACHA_CIPHER_PREFIX = "6e2e359a2568f98041ba0728dd0d6981e97e7aec1d4360c20a27afccfd9fae0b"
# RFC 8439 §2.5.2 and §2.8.2
POLY_VECTOR = (bytes.fromhex("85d6be7857556d337f4452fe42d506a80103808afb0db2fd4abff6af4149f51b"), b"Cryptographic Forum Research Group", "a8061dc1305136c6c22b8baf0c0127a9")
AEAD_VECTOR = (bytes(range(0x80, 0xA0)), bytes.fromhex("070000004041424344454647"), bytes.fromhex("50515253c0c1c2c3c4c5c6c7"), "1ae10b594f09e26a7e902ecbd0600691")
