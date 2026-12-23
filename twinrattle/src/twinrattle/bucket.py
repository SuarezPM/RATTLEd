"""TR-T030: which reduced divergences are one. The signature is the class, the fields that differ, and the program's
tokens with its own names and its numbers and texts made alike."""
from __future__ import annotations

import hashlib
import re

from .reduce import TOKEN

KEYWORDS = set("as async await break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self "
               "static struct super trait true type unsafe use where while u8 u16 u32 u64 u128 usize i8 i16 i32 i64 i128 isize f32 f64 bool char str main".split())
DECLARES = re.compile(r"\b(?:fn|struct|enum|trait|type|mod|const|static|let(?:\s+mut)?|macro_rules!)\s+([A-Za-z_]\w*)|([a-z_]\w*)\s*:(?!:)|[|(,<]\s*([A-Za-z_]\w*)\s*[|,:>]|'([a-z]\w*)")


def normalized(src: str) -> str:
    own = {n for m in DECLARES.finditer(src) for n in m.groups() if n} - KEYWORDS
    names, out = {}, []
    for t in TOKEN.findall(src):
        if t.isspace() or t.startswith("//"):
            continue
        if t in own:
            t = names.setdefault(t, f"n{len(names)}")
        elif re.fullmatch(r"\d\w*", t):
            t = "0" + re.sub(r"^(0x[0-9a-fA-F_]+|[\d_]+)", "", t)
        elif t[0] == '"':
            t = '""'
        out.append(t)
    return " ".join(out)


def signature(cls: str, fields: tuple[str, ...], src: str) -> str:
    return f"{cls}-" + hashlib.sha256("\n".join([cls, *sorted(fields), normalized(src)]).encode()).hexdigest()[:12]


def buckets(cases: list[dict]) -> dict[str, dict]:
    """`cases` have case_id, class, fields and src (reduced). The shortest program stands for its bucket."""
    out: dict[str, dict] = {}
    for c in cases:
        b = out.setdefault(signature(c["class"], tuple(c["fields"]), c["src"]), {"members": [], "representative": c})
        b["members"].append(c["case_id"])
        b["representative"] = min(b["representative"], c, key=lambda x: (len(x["src"]), x["case_id"]))
    return out
