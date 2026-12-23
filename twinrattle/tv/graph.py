"""TR-T034: every item that `main` reaches, on both sides, with its path. Usage: graph.py WORK ALL.terms NAMES OUT.json

A side is {id: [kind, path, text, [ids that it names]]}. The compiler's text is `listing terms`, the reference's stage 0's."""
import json
import re
import subprocess
import sys
from pathlib import Path

from twinrattle.build_r import ANTT, RATTLE_DIR

NAMES_ID = r"(?:function|impl_term|named_term|static_constant|static_pointer|thread_local_pointer)"


def reach(items: dict, root: int) -> dict:
    seen, todo = {}, [root]
    while todo:
        i = todo.pop()
        if i in seen:
            continue
        seen[i] = items.get(i)
        todo += items[i][3] if i in items else []
    return seen


def compiler(terms: Path, names: Path) -> dict:
    paths: dict[tuple[str, str], list] = {}
    for l in names.read_text().splitlines():
        n, kind, i, name = l.split(" ", 3)
        paths.setdefault((n, kind), []).append((int(i), name))
    out, head = {}, None
    for l in terms.open():
        m = re.match(r'"Quoted-(\d+)\.(function|declaration)-(\d+)" (:|=) (.*)', l)
        if not m:
            continue
        i, name = paths[m[1], m[2]][int(m[3])]
        if m[4] == ":":
            head = m[5].split(".")[-1].strip('"')
        else:
            t = m[5]
            uses = [int(x) for x in re.findall(rf'"RattleLanguage\.Syntax\.{NAMES_ID}" (\d+)', t)]
            if head == "Impl":
                uses += [int(x) for x in re.findall(r"methods = .*", t) and re.findall(r"\b(\d{9,})\b", re.search(r"methods = (.*)", t)[1])]
            out[i] = [head, name, t, uses]
    return out


def record(s: str, at: int) -> str:
    depth = 0
    for m in re.compile(r"[{}]").finditer(s, at):
        depth += 1 if m[0] == "{" else -1
        if not depth:
            return s[at:m.end()]
    raise ValueError("open record")


KIND = {"code": "Function", "type": "TypeDefinition", "impl": "Impl", "static": "Static", "thread_local": "ThreadLocal"}


def reference(work: Path) -> dict:
    out = {}
    for f in (work / "src").glob("Mir*.antt"):
        s = f.read_text()
        for m in re.finditer(r"BuiltIn\.of_(code|type|impl|thread_local) (\d+) (?=record)|BuiltIn\.of_(static) (?=record)", s):
            t = record(s, m.end())
            kind = m[1] or m[3]
            i = int(m[2]) if m[2] else int(re.search(r"id = (\d+)", t)[1])
            uses = [int(x) for x in re.findall(rf"M\.{NAMES_ID} (\d+)", t)]
            if kind == "impl":
                uses += [int(x) for x in re.findall(r"\((\d+), ", t[t.index("methods = "):])]
            out[i] = [KIND[kind], None, t, uses]
    return out


def name_reference(work: Path, items: dict) -> dict[int, str]:
    """Fills in the paths, and returns those of the traits that the impls are of."""
    traits = {int(re.search(r"trait = (\d+)", v[2])[1]) for v in items.values() if v and v[0] == "Impl"}
    ids = sorted({i for i, v in items.items() if v} | traits)
    src = work / "src"
    (src / "TvPaths.antt").write_text((RATTLE_DIR / "reference/stage0/imports").read_text() + "from Build.Every use value as Every\nabbrev pub value : List (List ℕ)\nvalue = paths_of Every ("
                                      + "".join(f"{i} ∷ " for i in ids) + "[])\n")
    if "pub mod TvPaths\n" not in (src / "Lib.antt").read_text():
        (src / "Lib.antt").write_text((src / "Lib.antt").read_text() + "pub mod TvPaths\n")
    r = subprocess.run([str(ANTT), "nf", "--whole", "--step-limit", "400000000000", "--memory-limit", "256GiB", "src/TvPaths.antt", "value"], cwd=work, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-1500:])
    named = {i: "".join(chr(int(n)) for n in re.findall(r"\d+", p)) for i, p in zip(ids, r.stdout.replace("\n", " ").split("[]"))}
    for i, v in items.items():
        if v:
            v[1] = named[i]
    return {i: named[i] for i in traits}


if __name__ == "__main__":
    work = Path(sys.argv[1]).resolve()
    c = compiler(Path(sys.argv[2]), Path(sys.argv[3]))
    cr = reach(c, next(i for i, v in c.items() if v[1] == "cases::main"))
    r = reference(work)
    main = int((work / "Main").read_text().split()[-1])
    rr = reach(r, main)
    traits = name_reference(work, rr)
    for side, all_, got in (("compiler", c, cr), ("reference", r, rr)):
        print(side, len(all_), "items,", len(got), "reached,", sum(v is None for v in got.values()), "without a definition:", [i for i, v in got.items() if v is None][:8])
    json.dump({"compiler": cr, "reference": rr, "traits": traits}, open(sys.argv[4], "w"), ensure_ascii=False)
