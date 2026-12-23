"""TR-T035: an AnTT project that states, for each pair of Φ, that the two sides are the same up to tables and ids.
Usage: rung_a.py WORK MIR LISTING GRAPH.json PHI-DIR OUT — it writes OUT, checks it, and prints what holds.

Each statement is tried by `refl` alone. `Good.antt` has the statements, and `Bad.antt` the controls that AnTT has to refuse: each
type and signature against the next one's partner, if those differ in text, and each type with a field more."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from twinrattle.build_r import ANTT, RATTLE_DIR

HERE = Path(__file__).resolve().parent
work, mir, listing, graph, phid, out = (Path(a).resolve() for a in sys.argv[1:7])
g = json.loads(graph.read_text())
phi = {int(a): b for a, b in json.loads((phid / "phi.json").read_text())["phi"].items()}
c = {int(i): v for i, v in g["compiler"].items()}
src = out / "src"
src.mkdir(parents=True, exist_ok=True)

ids = [i for i in c if i in phi and c[i][0] in ("Function", "TypeDefinition")]
order = [i for i in ids if c[i][0] == "Function"] + [i for i in ids if c[i][0] == "TypeDefinition"]
(out / "ids").write_text(" ".join(map(str, order)) + "\n")
terms = subprocess.run([str(listing), "terms", str(out / "ids")], stdin=mir.open(), capture_output=True, text=True, check=True).stdout
(out / "terms").write_text(terms)
(src / "Lib.antt").write_text("")
subprocess.run(["awk", "-v", "crates=Quoted-0.code", "-v", "terms=RattleGenerated.Terms", "-f", str(RATTLE_DIR / "bootstrap/recheck/quote.awk"), "terms"], cwd=out, check=True, capture_output=True)
quoted = sorted(src.glob("Mir*.antt"), key=lambda p: int(p.stem[3:]))
item = {}  # id → (module, name)
for q in quoted:
    text = q.read_text()
    (src / f"Compiler{q.stem[3:]}.antt").write_text(text.replace("from std.Bool", "from RattleDenotation.Coroutine use resumed\nfrom std.Bool", 1))  # an async body
    for m in re.finditer(r"abbrev pub (item(\d+)) :", text):
        item[order[int(m[2]) - 1]] = (f"Compiler{q.stem[3:]}", m[1])
    q.unlink()
for extra in ("Crates", "Indices"):
    (src / f"{extra}.antt").unlink(missing_ok=True)

where = {}
wanted = {phi[i] for i in ids}
for f in (work / "src").glob("Mir*.antt"):
    for m in re.finditer(r"of_(?:code|type) (\d+) ", f.read_text()):
        if int(m[1]) in wanted:
            where[int(m[1])] = f
for f in set(where.values()):
    link = src / f"Reference{f.stem[3:]}.antt"
    link.unlink(missing_ok=True)
    link.symlink_to(f)
(src / "RungA.antt").write_text((HERE / "lib_RungA.antt").read_text())
(src / "Phi.antt").write_text((phid / "Phi.antt").read_text())

mods = sorted({f"Reference{f.stem[3:]}" for f in where.values()})
head = "from Build.Phi use functions, impls, statics, types\n" + "".join(f"from Build.{m} use value as {m.lower()}\n" for m in mods)
used = sorted({m for m, _ in item.values()})
head += "".join(f"from Build.{m} use {', '.join(n for mm, n in item.values() if mm == m)}\n" for m in used)
head += ("from Build.RungA use Ids, code_at, compiler, full_type, over, reference, signature, type_at\nfrom std.List use List, [], ◌++◌, ◌∷◌\nfrom std.Option use some\nfrom std.Path use refl, ◌≡◌\n"
         "use RattleLanguage.Syntax as M\n\nabbrev ids : Ids\nids = types ++ functions ++ impls\n")
at = lambda i, kind: f"({kind}_at {phi[i]} reference{where[phi[i]].stem[3:]}.definitions)"
tys = [i for i in ids if c[i][0] == "TypeDefinition" and phi[i] in where]
fns = [i for i in ids if c[i][0] == "Function" and phi[i] in where]
shape = lambda i: re.sub(r"\d{5,}", "#", c[i][2][c[i][2].index("generics"):])
skeleton = lambda t: re.findall(r"\b[a-z_]+\b", re.sub(r"\b(cons|nil|M|RattleLanguage|Syntax|RattleGenerated|Terms|std|List|Option|Bool)\b", " ", t[t.index("body = "):]))
good, bad = [head], [head]
for n, i in enumerate(tys):
    side = f"some (full_type (compiler ids) {item[i][1]})"
    good.append(f"-- {c[i][1]}\npub type{n} : over (full_type reference) {at(i, 'type')} ≡ {side}\ntype{n} = refl\n")
    j = next((x for x in tys[n + 1:] + tys[:n] if shape(x) != shape(i)), None)  # two structs of one `u32` are equal
    if j is not None:
        bad.append(f"pub wrong_type{n} : over (full_type reference) {at(j, 'type')} ≡ {side}\nwrong_type{n} = refl\n")
    bad.append(f"pub more_fields{n} : over (full_type reference) {at(i, 'type')} ≡ some (full_type (compiler ids) (record {item[i][1]} {{ variants = (M.bool ∷ []) ∷ {item[i][1]}.variants }}))\nmore_fields{n} = refl\n")
for n, i in enumerate(fns):
    side = f"some (signature (compiler ids) {item[i][1]})"
    good.append(f"-- {c[i][1]}\npub signature{n} : over (signature reference) {at(i, 'code')} ≡ {side}\nsignature{n} = refl\n")
    bad.append(f"pub wrong_signature{n} : over (signature reference) {at(i, 'code')} ≡ some (signature (compiler ids) (record {item[i][1]} {{ parameters = M.bool ∷ {item[i][1]}.parameters }}))\nwrong_signature{n} = refl\n")
r = {int(i): v for i, v in g["reference"].items()}
bodies = [i for i in fns if skeleton(c[i][2]) == skeleton(r[phi[i]][2])]  # the others can't be equal
for n, i in enumerate(bodies):
    good.append(f"-- {c[i][1]}\npub body{n} : over (λ f. f.body) {at(i, 'code')} ≡ some ({item[i][1]}.body)\nbody{n} = refl\n")
    bad.append(f"pub wrong_body{n} : over (λ f. f.body) {at(i, 'code')} ≡ some (M.seq M.unreachable {item[i][1]}.body)\nwrong_body{n} = refl\n")
(src / "Good.antt").write_text("\n".join(good))
(src / "Bad.antt").write_text("\n".join(bad))
(src / "Lib.antt").write_text("".join(f"pub mod {m}\n" for m in ["Phi", "RungA", *used, *mods, "Good", "Bad"]))

j = json.loads((work / "antt-project.json").read_text())
gen = RATTLE_DIR / "logic/generated"
j["mounts"] = {k: str(Path(v).resolve()) for k, v in j["mounts"].items()} | {"RattleGenerated": str(gen)}
for k, v in json.loads((gen / "antt-project.json").read_text())["mounts"].items():
    j["mounts"].setdefault(k, str((gen / v).resolve()))
(out / "antt-project.json").write_text(json.dumps(j, indent=1))

res = {"types": len(tys), "functions": len(fns), "bodies that may be equal": len(bodies)}
for m in ("Good", "Bad"):
    t = time.time()
    r = subprocess.run([str(ANTT), "check", *(["--no-cache"] if "--fresh" in sys.argv else []), f"src/{m}.antt"], cwd=out, capture_output=True, text=True)
    text = r.stdout + r.stderr
    (out / f"{m}.log").write_text(text)
    n = re.search(r"(\d+) declaration\(s\) admitted, (\d+) rejected", text)
    res[m] = {"exit": r.returncode, "admitted": int(n[1]) - 1 if n else None, "rejected": int(n[2]) if n else None, "s": round(time.time() - t, 1), "statements": (src / f"{m}.antt").read_text().count("= refl")}
    if m == "Good":
        names = {f"type{k}": c[i][1] for k, i in enumerate(tys)} | {f"signature{k}": c[i][1] for k, i in enumerate(fns)} | {f"body{k}": c[i][1] for k, i in enumerate(bodies)}
        res["refused"] = sorted({f"{x}: {names[x]}" for x in re.findall(r"in `(\w+)`", text) if x in names})
print(json.dumps(res, indent=1, ensure_ascii=False))
