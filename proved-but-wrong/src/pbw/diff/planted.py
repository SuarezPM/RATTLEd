"""Control for data_pair (PB-T037): does each pair see faults planted in the entry?

The iluebbe entries publish their own (tests/bugs.py: a file, a text that it has once, its replacement), read here as
data. For the other entries, the list below, without changes that can't be observed: Paeth's `da < db` (a tie means a = b, or
c between them, and then dc is 0) and rattle-png's width limit (its size limit is lower). A fault counts as seen if some case is labeled, or the program dies or hangs.

Usage: python -m pbw.diff.planted WORK PAIR CASES SEED"""
import ast
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

from rattle_lab import corpus

from . import build, encoding_pair, json_pair, regex
from .data_pair import PAIRS, Run
from .json_pair import entry

OWN = {
    "sha256sum": [("crate/sha256/src/lib.rt", a, b) for a, b in [
        ("x.rotate_right(2) ^", "x.rotate_right(3) ^"), ("(x >> 3)", "x.rotate_right(3)"), ("ROUND_KEYS[r + 7], w[r + 7]", "ROUND_KEYS[r + 6], w[r + 7]"),
        ("idx > PAD_THRESHOLD", "idx >= PAD_THRESHOLD"), ("wrapping_mul(8)", "wrapping_mul(4)"), ("if len < need {", "if len <= need {"),
        ("pos = need;", "pos = need - 1;"), ("while len - pos >= BLOCK_BYTES", "while len - pos > BLOCK_BYTES + 64"), ("self.buf[idx] = 0x80;", "self.buf[idx] = 0x81;"),
        ("state[7] = state[7].wrapping_add(h);", "state[7] = state[7].wrapping_add(g);"), ("*b\"0123456789abcdef\"", "*b\"0123456789ABCDEF\"")]],
    "sidewinder": [("poly1305/src/lib.rt", "let f0 = h0 + c2 * 5;", "let f0 = h0 + c2 * 4;"), ("poly1305/src/lib.rt", "let g0_raw = st.h0 + 5;", "let g0_raw = st.h0 + 4;"),
                   ("poly1305/src/lib.rt", "let nh2 = h2 + (f1 >> 44);", "let nh2 = h2;"), ("poly1305/src/lib.rt", "let nh1 = f1 & 0x0000_0fff_ffff_ffffu64;", "let nh1 = h1;"),
                   ("poly1305/src/lib.rt", "    buf[rem] = 1;", "    buf[rem] = 2;"), ("poly1305/src/lib.rt", "let r2 = (r >> 88) as u64;", "let r2 = (r >> 89) as u64;"),
                   ("scalar/src/lib.rt", "block_counter.wrapping_add(1)", "if block_counter == 0xffff_ffff { 1 } else { block_counter + 1 }"),
                   ("simd8/src/lib.rt", "block_counter = block_counter.wrapping_add(8);", "block_counter = block_counter.wrapping_add(7);"),
                   ("simd8/src/lib.rt", "init.v12 = init.v12 + inc8;", ""), ("avx2/src/lib.rt", "counter.wrapping_add(blocks6)", "counter.wrapping_add(blocks6 & 7)"),
                   ("avx2/src/lib.rt", "counter.wrapping_add(blocks_done)", "counter.wrapping_add(blocks_done + 1)"), ("aead/src/lib.rt", "let c = (ct.len() as u64)", "let c = (aad.len() as u64)"),
                   ("aead/src/lib.rt", "poly1305_update_padded(&mut st, aad);", "if aad.len() > 0 && aad.len() % 16 == 0 { poly1305_update_padded(&mut st, aad); }"),
                   ("aead/src/lib.rt", "        chacha20_xor(key, 1, nonce, data);\n        true\n    } else {", "        chacha20_xor(key, 1, nonce, data);\n        true\n    } else {\n        chacha20_xor(key, 1, nonce, data);")],
    "rattle-png": [("png/src/predict.rt", "da <= db && da <= dc", "da <= db && da < dc"), ("png/src/predict.rt", "db <= dc", "db < dc"), ("png/src/predict.rt", "((a as u16 + b as u16) / 2) as u8", "a / 2 + b / 2"),
                   ("png/src/rows.rt", "raw[i] = coded[i].wrapping_add(p);", "raw[i] = coded[i] ^ p;"), ("png/src/rows.rt", "if i < stride { 0 }", "if i < stride { row[i] }"),
                   ("png/src/crc.rt", "0xedb88320", "0xedb88321"), ("pngcodec/src/read.rt", "if n != size {", "if n > size {"), ("pngcodec/src/read.rt", "!tail.is_empty() || data", "data"),
                   ("pngcodec/src/read.rt", "if filter > 4 ||", "if"), ("pngcodec/src/read.rt", "header[12] != 0", "header[12] > 1"), ("pngcodec/src/read.rt", "if tag != b\"IDAT\" ||", "if"),
                   ("pngcodec/src/read.rt", "png::crc32(png::crc32(0, tag), data) !=", "false && 0 !="), ("pngcodec/src/write.rt", "level > 10", "level > 9"), ("pngcodec/src/write.rt", "prev.copy_from_slice(line);", ""),
                   ("pngcodec/src/lib.rt", "width == 0 ||", ""), ("pngcodec/src/lib.rt", "channels != 3 && channels != 4", "channels != 3 && channels != 4 && channels != 2")],
}


def bugs(name: str, checkout: Path) -> list[tuple[str, str, str]]:
    if name in OWN:
        return OWN[name]
    text = (checkout / "tests" / "bugs.py").read_text()
    name = {"coilson-trees": "coilson"}.get(name, name)
    found = next(ast.literal_eval(n.value) for n in ast.parse(text).body if isinstance(n, ast.Assign) and n.targets[0].id == "BUGS")
    return [(f"{name}/src/{f}", a, b) for f, a, b in found]


OLDER = {"coilregex": regex.ENTRY, "coilson": "ce:iluebbe-coilson@", "coilback": "ce:iluebbe-coilback@"}


def older(name: str, src: Path, work: Path, n: int, seed: int) -> int:
    """How many cases one of the pairs of PB-T032…T034 flags in the entry at `src`."""
    corpus.checkout, real = (lambda e: src), corpus.checkout
    try:
        if name == "coilregex":
            cs = regex.cases(n, seed)
            return sum(regex.disagree(a, b, c[0]) for c, (a, b) in zip(cs, regex.Pair(work).outcomes(cs)))
        if name == "coilson":
            cs = json_pair.cases(n, seed)
            return sum(l not in (None, "range") for l in map(json_pair.label, cs, json_pair.Pair(name, work).answers(cs)))
        return sum(map(bool, encoding_pair.Pair(name, work).labels(encoding_pair.cases(name, n, seed))))
    finally:
        corpus.checkout = real


def main(argv: list[str]) -> int:
    work, name, n, seed = Path(argv[0]).resolve(), argv[1], int(argv[2]), int(argv[3])
    e = entry(OLDER.get(name) or PAIRS[name].prefix)
    checkout = corpus.checkout(e)
    if name not in OLDER:
        run = Run.__new__(Run)
        run.pair, run.entry = PAIRS[name](), e
        r = random.Random(seed)
        cs = [run.pair.case(r) for _ in range(n)]
    rows = []
    for k, (file, old, new) in enumerate(bugs(name, checkout)):
        w = work / f"b{k}"
        shutil.copytree(checkout, w / "src", ignore=shutil.ignore_patterns(".git"), dirs_exist_ok=True)
        text = (checkout / file).read_text()
        if text.count(old) != 1:
            rows.append({"file": file, "old": old, "new": new, "result": f"not planted: {text.count(old)} places"})
            continue
        (w / "src" / file).write_text(text.replace(old, new))
        try:
            if name in OLDER:
                (w / "out").mkdir(exist_ok=True)
                seen = older(name, w / "src", w / "out", n, seed)
            else:
                run.exe = build.program(w / "src", run.pair.crates, w / "out")
                seen = sum(map(bool, run.labels(cs)))
            result = f"seen in {seen}" if seen else "MISSED"
        except subprocess.TimeoutExpired:
            result = "seen: hangs"
        except (AssertionError, IndexError):
            result = "seen: garbled answer"
        except RuntimeError as e:
            result = "seen: dies" if " ended with " in str(e) else f"refused: {str(e)[:160]}"
        rows.append({"file": file, "old": old, "new": new, "result": result})
    seen = sum(x["result"].startswith("seen") for x in rows)
    print(json.dumps({"pair": name, "entry": e["id"], "seed": seed, "cases": n, "planted": sum(not x["result"].startswith(("not", "refused")) for x in rows), "seen": seen, "faults": rows},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
