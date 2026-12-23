"""TR-T033: the functions of one crate, from the reference's MIR (stage0's WORK) and the compiler's (`listing terms`), as
one AnTT project that states each pair's equality. Usage: extract.py WORK COMPILER.terms COMPILER.names CRATE-NUMBER CRATE OUT

Only text is moved: AnTT reads both sides as terms of RattleLanguage.Syntax.Function. A reference function is taken by its
id from the module that stage0 printed; its name comes from AnTT (`paths_of Every`)."""
import json
import re
import subprocess
import sys
from pathlib import Path

from twinrattle.build_r import ANTT, RATTLE_DIR

work, terms, names, number, crate, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5], Path(sys.argv[6]).resolve()


def record(s: str, at: int) -> str:
    """The record that starts at `at`, to its closing brace. MIR has no text with a brace in it."""
    depth, i = 0, s.index("{", at)
    for j in range(i, len(s)):
        depth += {"{": 1, "}": -1}.get(s[j], 0)
        if not depth:
            return s[at:j + 1]
    raise ValueError("open record")


ref: dict[int, tuple[str, str]] = {}
for f in (work / "src").glob("Mir*.antt"):
    s = f.read_text()
    for m in re.finditer(r"of_(code|type|impl) (\d+) (?=record)", s):
        ref[int(m[2])] = (m[1], record(s, m.end()))
first = int(re.search(r"count = (\d+)", (work / f"Crate_{crate}").read_text()[:400])[1]) if re.search(r"count = (\d+)", (work / f"Crate_{crate}").read_text()[:400]) else 0
ids = sorted(i for i in ref if i >= first)
(work / "src" / "TvPaths.antt").write_text((RATTLE_DIR / "reference/stage0/imports").read_text() + "from Build.Every use value as Every\nabbrev pub value : List (List ℕ)\nvalue = paths_of Every ("
                                           + "".join(f"{i} ∷ " for i in ids) + "[])\n")
lib = work / "src" / "Lib.antt"
if "TvPaths" not in lib.read_text():
    lib.write_text(lib.read_text() + "pub mod TvPaths\n")
r = subprocess.run([str(ANTT), "nf", "--whole", "--step-limit", "400000000000", "--memory-limit", "256GiB", "src/TvPaths.antt", "value"], cwd=work, capture_output=True, text=True)
if r.returncode:
    sys.exit(r.stderr[-1500:])
paths = ["".join(chr(int(n)) for n in re.findall(r"\d+", p)) for p in r.stdout.replace("\n", " ").split("[]")][:len(ids)]
reference = {p: (i, *ref[i]) for p, i in zip(paths, ids)}
comp = {}
lines = terms.read_text().splitlines()
order = {"function": [], "declaration": []}
for l in names.read_text().splitlines():
    n, kind, i, name = l.split(" ", 3)
    if n == number:
        order[kind].append((int(i), name))
for a, b in zip(lines, lines[1:]):
    m = re.match(r'"Quoted-0\.(function|declaration)-(\d+)" : "RattleLanguage\.Syntax\.(\w+)"', a)
    if m:
        i, name = order[m[1]][int(m[2])]
        comp[name] = (i, m[3], b.split(" = ", 1)[1])
print("reference:", {p: v[:2] for p, v in reference.items()})
print("compiler:", {p: v[:2] for p, v in comp.items()})
json.dump({"reference": reference, "compiler": comp}, out.open("w"), ensure_ascii=False)
