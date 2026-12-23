"""PNG (W3C, 3rd edition) reduced to what rattle-png documents: 8-bit RGB or RGBA, no interlacing, only IHDR, IDAT and IEND
(PB-T036). Anything else is refused, as the README says. The filters are written from the standard's formulas."""
import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"


def chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def chunks(png: bytes) -> list[tuple[bytes, bytes]] | None:
    out, i = [], 8
    if png[:8] != SIGNATURE:
        return None
    while i < len(png):
        if len(png) - i < 12:
            return None
        n = struct.unpack_from(">I", png, i)[0]
        if n > len(png) - i - 12 or zlib.crc32(png[i + 4:i + 8 + n]) != struct.unpack_from(">I", png, i + 8 + n)[0]:
            return None
        out.append((png[i + 4:i + 8], png[i + 8:i + 8 + n]))
        i += 12 + n
    return out


def predict(f: int, a: int, b: int, c: int) -> int:
    if f == 4:  # Paeth: the nearest of a, b, c to a + b - c, ties in that order
        p = a + b - c
        return min((a, b, c), key=lambda x: abs(p - x))
    return [0, a, b, (a + b) // 2][f]


def unfilter(rows: bytes, row: int, bpp: int) -> bytes | None:
    prev, out = bytes(row), []
    for i in range(0, len(rows), row + 1):
        f, line = rows[i], bytearray(rows[i + 1:i + 1 + row])
        if f > 4:
            return None
        for x in range(row):
            a, c = (line[x - bpp], prev[x - bpp]) if x >= bpp else (0, 0)
            line[x] = (line[x] + predict(f, a, prev[x], c)) & 255
        out.append(bytes(line))
        prev = out[-1]
    return b"".join(out)


def filtered(pixels: bytes, row: int, bpp: int, filters: list[int]) -> bytes:
    prev, out = bytes(row), []
    for k, f in enumerate(filters):
        line = pixels[k * row:(k + 1) * row]
        out.append(bytes([f]) + bytes((line[x] - predict(f, *((line[x - bpp], prev[x], prev[x - bpp]) if x >= bpp else (0, prev[x], 0)))) & 255 for x in range(row)))
        prev = line
    return b"".join(out)


def rows(png: bytes) -> tuple[int, int, int, bytes, bool] | None:
    """Width, height, channels, filtered rows, and whether bytes follow the zlib stream."""
    cs = chunks(png)
    if not cs or cs[0][0] != b"IHDR" or len(cs[0][1]) != 13 or cs[-1] != (b"IEND", b"") or len(cs) < 3 or any(t != b"IDAT" for t, _ in cs[1:-1]):
        return None
    w, h, depth, color, method, filt, interlace = struct.unpack(">IIBBBBB", cs[0][1])
    if (depth, method, filt, interlace) != (8, 0, 0, 0) or color not in (2, 6) or not 0 < w < 2**31 or not 0 < h < 2**31:
        return None
    bpp = 3 if color == 2 else 4
    size = (w * bpp + 1) * h
    if size > 1 << 28:
        return None
    z = zlib.decompressobj()
    try:
        data = z.decompress(b"".join(d for _, d in cs[1:-1]), size + 1)
    except zlib.error:
        return None
    if len(data) != size:
        return None
    if not z.eof:
        try:
            if z.decompress(z.unconsumed_tail) or not z.eof:
                return None
        except zlib.error:
            return None
    return w, h, bpp, data, bool(z.unused_data)


def decode(png: bytes) -> tuple[int, int, int, bytes] | None:
    r = rows(png)
    if r is None or r[4]:
        return None
    pixels = unfilter(r[3], r[0] * r[2], r[2])
    return None if pixels is None else (*r[:3], pixels)
