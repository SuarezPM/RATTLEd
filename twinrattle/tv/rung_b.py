"""TR-T037: states and tries Rung B for each function of a graph that has no call, loop or access to memory once promoted.
Usage: rung_b.py WORK MIR LISTING GRAPH.json PHI-DIR OUT [--only REGEX] [--sample N] [--jobs N] [--fresh] [--wrong]

One AnTT file per function. The claim: for all arguments of the parameters' types, on x86_64 and with any other declarations, both
functions have one result by `result_of`, defined or not; `same_where` turns that into one denotation where it is defined.
OUT/results.jsonl gets a row for each. `--wrong` states each against the function after it with the same signature, which has to fail."""
import argparse
import json
import random
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from concrete import BINDER, Types, Unsupported, field, hypotheses, items, parse, sample, shape
from match import TUPLES, tuple_size
from shape import SCALARS, proof
from twinrattle.build_r import ANTT, RATTLE_DIR

HERE = Path(__file__).resolve().parent
OUTSIDE = ("call", "loop", "store", "load", "vector", "bulk", "read_constant", "with_storage", "with_witness", "abort", "address_of", "intrinsic", "variant_at", "unreachable",
           "static_pointer", "thread_local_pointer", "table_pointer", "function_pointer", "c_function_pointer")
PROOFS = ("simp (FACTS) refl", "simp (FACTS) grind_qf", "grind_qf only (FACTS)",
          "grind_qf only (FACTS) steps 300000000", "simp (FACTS) refl steps 300000000")  # tried in this order; the last two with --long
INTS = {"usize": "u64", "isize": "i64"} | {f"int {t}": t for t in "u8 u16 u32 u64 u128 i8 i16 i32 i64 i128".split()}


def plain(text: str) -> str:
    """The compiler's text with short names, as the reference's has."""
    return re.sub(r'"[\w.]*\.(\w+)"', r"\1", text).replace("M.", "")


def body_on_x86_64(text: str) -> str:
    """The body with `usize` as `u64`. Two functions that differ only in that are one function there, and so no wrong pair."""
    body = plain(text).split("body = ")[1]
    return re.sub(r"\busize\b", "(int u64)", re.sub(r"\bisize\b", "(int i64)", body))


def outside(text: str) -> set[str]:
    body = plain(text)
    body = body[body.index("body = "):]
    return {k for k in OUTSIDE if re.search(rf"\b{k}\b", body)}


def signature(text: str) -> tuple[list[str], str]:
    t = plain(text)
    head = t[t.index("parameters = "):t.index("; variables = ")]
    parameters, result = head.split("; result = ")
    flat = lambda x: x if isinstance(x, str) else " ".join(map(flat, x))
    return [flat(x) for x in items(parse(parameters.removeprefix("parameters = ")))], flat(parse(result))


def result_type(ty: str) -> str | None:
    if ty in INTS:
        return f"(scalar (M.int M.{INTS[ty]}))"
    if ty == "bool":
        return "(scalar M.bool)"
    if m := re.fullmatch(r"(float|maybe_nan) (binary\d+)", ty):
        return f"(scalar (M.{m[1]} {m[2]}))"
    return None


def statement(name: str, theirs: str, reference: str, parameters: list[str], result: str, proof: str) -> str:
    binders = "(types : ℕ → Option M.TypeDefinition) (impls : ℕ → Option M.Impl) (any : ℕ) (locals : ℕ → Option M.ThreadLocal)"
    names = [f"a{k}" for k in range(len(parameters))]
    values = " ∷ ".join([f"bool {n}" if p == "bool" else f"int M.{INTS[p]} {n}" for n, p in zip(names, parameters)] + ["[]"])
    values = f"({values})"
    given = "".join(f" ({n} : {'Bool' if p == 'bool' else 'ℤ'})" for n, p in zip(names, parameters))
    ranges = [(n, INTS[p]) for n, p in zip(names, parameters) if p != "bool"]
    hypotheses = "".join(f"\n    → fits M.{t} {n} ≡ true" for n, t in ranges)
    ty = f"{binders}{given}{hypotheses}\n    → result_of (declarations types impls any locals) mine {values} {result}\n    ≡ result_of (declarations types impls any locals) {theirs} {values} {result}"
    bools = [n for n, p in zip(names, parameters) if p == "bool"]
    clauses = []
    for k in range(1 << len(bools)):
        fixed = {b: ("true" if k >> j & 1 else "false") for j, b in enumerate(bools)}
        left = " ".join(["same types impls any locals", *(fixed.get(n, n) for n in names), *(f"in_{n}" for n, _ in ranges)])
        facts = ", ".join([f"in_{n}" for n, _ in ranges] + sorted({f"fits-wrap M.{t}" for _, t in ranges}))
        clauses.append(f"{left} = " + (proof.replace("FACTS", facts) if facts else "refl"))
    # Two functions that `result_of` doesn't cover would be equal too, so each needs arguments for which it gives a value.
    def at(k: int) -> str:
        return "(" + " ∷ ".join([f"bool {'true' if k else 'false'}" if p == "bool" else f"int M.{INTS[p]} (pos {k})" for p in parameters] + ["[]"]) + ")"
    nothing = "(declarations (λ _. none) (λ _. none) 0 (λ _. none))"
    tries = " || ".join(f"is_some (result_of {nothing} {theirs} {at(k)} {result})" for k in (range(4) if parameters else (0,)))
    witness = f"\npub defined : ({tries}) ≡ true\ndefined = refl\n"
    return (f"-- {name}\nabbrev mine : M.Function\nmine = without_terms (promote (given (code_at {reference})))\n\npub same : {ty}\n" + "\n".join(clauses) + "\n" + witness)


NEVER = 1 << 32  # the reference's id of `!`, which it defines itself (`never_type` in Encoding/BuiltIn.antt); the compiler's side never names it
TYPED_HEAD = """from Build.Given use declarations, given
from Build.Outcome use gives
from Build.Promote use promote, without_terms
from Build.Rename use Ids, renamed
from Build.RungA use code_at
from Prim.Native.Nat use ℕ, ◌^◌
from RattleDenotation.Tables use builds_tables
from RattleIeee.Bits use nan_bits
from RattleIeee.Float use binary32, binary64
from RattleIntegers.Integer use pos, ℤ
from RattleLanguage.Floats use is_pattern
from RattleLanguage.Options use is_some
from RattleLanguage.Types use a_const, instance_of, next_arg, no_args, scalar
from RattleLanguage.Value use Provenance, aggregate, bool, fits, float, int, maybe_nan, next_value, no_provenance, no_values, ptr, unit
from RattleSep.Proofs.Operators use fits-wrap
from native.Bool use eqb, leb, ltb
from std.Bool use cond, false, true, ◌||◌
from std.List use [], ◌∷◌
from std.Option use Option, none, some
from std.Path use refl, ◌≡◌
use RattleLanguage.Syntax as M
"""


def typed(text: str, types: Types) -> tuple[list, str]:
    """Every form that the arguments can have together, and the result's type, of a function that isn't generic."""
    env = types.environment(text)
    forms = [("[]", ())]
    for q in reversed(items(parse(field(text, "parameters")))):
        forms = [(f"{v} ∷ {rest}", (*k, *more)) for v, k in types.values(types.of(q, env)) for rest, more in forms]
        if len(forms) > 16:
            raise Unsupported("many forms")
    result = types.text(types.of(parse(field(text, "result")), env))
    for t in re.findall(r'named_term"? (\d+)', field(text, "terms")):
        types.use(int(t))
    return forms, result


def filled(text: str, names: list[str]) -> str:
    names = iter(names)
    return re.sub("@", lambda _: next(names), text)


def typed_statement(name: str, theirs: str, reference: str, forms: list, result: str, ids: dict[int, int], definitions: dict[int, str], keep: bool, proof: str) -> str:
    known = "".join(f"cond (eqb id {i}) (some {n}) (" for i, n in definitions.items()) + f"cond (eqb id {NEVER}) (some never) (types id)" + ")" * len(definitions)
    table = "".join(f"({b}, {a}) ∷ " for a, b in ids.items()) + "[]"
    binders = "(types : ℕ → Option M.TypeDefinition) (impls : ℕ → Option M.Impl) (any : ℕ) (locals : ℕ → Option M.ThreadLocal)"
    drop = "" if keep else "without_terms "
    out = [f"-- {name}\nabbrev mine : M.Function\nmine = {drop}(renamed ({table}) (promote (given (code_at {reference}))))\n\nabbrev theirs : M.Function\ntheirs = {drop}{theirs}\n",
           "abbrev never : M.TypeDefinition\nnever = record { generics = record { parameter_count = 0; terms = [] }; variants = []; repr = record { orders = []; discriminants = []; tag = none; align = 1; valid = none }; hides_niche = false }\n",
           f"abbrev known : (ℕ → Option M.TypeDefinition) → ℕ → Option M.TypeDefinition\nknown types id = {known}\n",
           "pub tables : builds_tables mine ≡ builds_tables theirs\ntables = refl\n"]
    at = "(declarations (known types) impls any locals)"
    tries = []
    for j, (value, kinds) in enumerate(forms):
        names = [f"a{k}" for k in range(len(kinds))]
        facts = [h for k, n in zip(kinds, names) for h in hypotheses(k, n)]
        given = "".join(f" ({n} : {BINDER.get(k[0], 'ℕ')})" for k, n in zip(kinds, names))
        v = f"({filled(value, names)})"
        wraps = [f"fits-wrap M.{t}" for t in sorted({k[1] for k in kinds if k[0] == "int"})]
        listed = ", ".join([f"h{k}" for k in range(len(facts))] + wraps)
        left = " ".join([f"same{j} types impls any locals", *names, *(f"h{k}" for k in range(len(facts)))])
        out.append(f"pub same{j} : {binders}{given}" + "".join(f"\n    → {h}" for h in facts) + f"\n    → gives {at} mine {v} {result}\n    ≡ gives {at} theirs {v} {result}\n{left} = " + (proof.replace("FACTS", listed) if listed else "refl") + "\n")
        tries += [f"is_some (gives (declarations (known (λ _. none)) (λ _. none) 0 (λ _. none)) theirs ({filled(value, [sample(k, n) for k in kinds])}) {result})" for n in (range(3) if kinds else (0,))]
    out.append(f"pub defined : ({' || '.join(tries)}) ≡ true\ndefined = refl\n")
    return "\n".join(out)


STORY_HEAD = TYPED_HEAD.replace("from Build.Outcome use gives\n", "").replace("use Ids, renamed", "use calling, renamed") + "from Build.Answers use " + ", ".join(f"asks_{n}" for n in dict.fromkeys(SCALARS.values())) + "\nfrom Build.Known use known_story\nfrom Build.Story use arrives, asks_same, checked, is_of, split_same, told\nfrom RattleLanguage.Value use Value\n"


def calls(text: str) -> list[tuple[int, int]]:
    """(the local that gets the answer, the callee's id) of each call of a function by name, in the text's order."""
    body = plain(text)
    body = body[body.index("body = "):]
    return [(int(a), int(b)) for a, b in re.findall(r"\(\(\(call (\d+)\) \(\(function (\d+)\)", body)]


def followed(text: str, answers: dict[int, str], keep: bool) -> list[str]:
    try:
        return proof(text, answers, "", keep)
    except (Unsupported, IndexError, KeyError, TypeError):
        return []  # a statement that it can't follow


def story_statement(name: str, theirs: str, reference: str, count: int, forms: list, result: str, ids: dict[int, int], definitions: dict[int, str], keep: bool, callees: dict[int, int], proofs: list[str], way: int) -> str:
    """For any values as arguments, well typed or not, and any answers of the functions that it calls. `forms` only serve the witness."""
    known = "".join(f"cond (eqb id {i}) (some {n}) (" for i, n in definitions.items()) + f"cond (eqb id {NEVER}) (some never) (types id)" + ")" * len(definitions)
    table = "".join(f"({b}, {a}) ∷ " for a, b in ids.items()) + "[]"
    names_of = "".join(f"({b}, {a}) ∷ " for a, b in callees.items()) + "[]"
    drop = "" if keep else "without_terms "
    names = [f"a{k}" for k in range(count)]
    values = "(" + " ∷ ".join([*names, "[]"]) + ")"
    given = "".join(f" ({n} : Value)" for n in names)
    at = "(declarations (known types) impls any locals)"
    tries = " || ".join(f"arrives (known_story (declarations (known (λ _. none)) (λ _. none) 0 (λ _. none)) theirs ({filled(value, [sample(k, n) for k in kinds])}) {result})" for value, kinds in forms[:8] for n in (range(3) if kinds else (0,)))
    return f"""-- {name}
abbrev mine : M.Function
mine = calling ({names_of}) ({drop}(renamed ({table}) (promote (given (code_at {reference})))))

abbrev theirs : M.Function
theirs = {drop}{theirs}

abbrev never : M.TypeDefinition
never = record {{ generics = record {{ parameter_count = 0; terms = [] }}; variants = []; repr = record {{ orders = []; discriminants = []; tag = none; align = 1; valid = none }}; hides_niche = false }}

abbrev known : (ℕ → Option M.TypeDefinition) → ℕ → Option M.TypeDefinition
known types id = {known}

pub same : (types : ℕ → Option M.TypeDefinition) (impls : ℕ → Option M.Impl) (any : ℕ) (locals : ℕ → Option M.ThreadLocal){given}
    → told (known_story {at} mine {values} {result})
    ≡ told (known_story {at} theirs {values} {result})
{' '.join(['same types impls any locals', *names])} = {proofs[way]}

pub defined : ({tries}) ≡ true
defined = refl
"""


def main() -> None:
    p = argparse.ArgumentParser()
    for a in ("work", "mir", "listing", "graph", "phi", "out"):
        p.add_argument(a, type=lambda s: Path(s).resolve())
    p.add_argument("--only")
    p.add_argument("--sample", type=int)
    p.add_argument("--skip", type=Path, help="a results.jsonl whose proved functions aren't tried again")
    p.add_argument("--kind", choices=("constants", "functions"))
    p.add_argument("--jobs", type=int, default=5)
    p.add_argument("--timeout", type=int, default=60)
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--typed", action="store_true", help="state every function with the definitions of its types: structs, tuples, enums, floats and pointers")
    p.add_argument("--story", action="store_true", help="functions that call others, by lib_Story")
    p.add_argument("--quick", action="store_true", help="with --story: only by computation")
    p.add_argument("--long", action="store_true", help="only the proofs with a larger budget, for what failed without")
    p.add_argument("--wrong", action="store_true")
    a = p.parse_args()
    g = json.loads(a.graph.read_text())
    phi = {int(x): y for x, y in json.loads((a.phi / "phi.json").read_text())["phi"].items()}
    c, r = ({int(i): v for i, v in g[s].items() if v} for s in ("compiler", "reference"))
    src = a.out / "src"
    src.mkdir(parents=True, exist_ok=True)
    rows, todo, typing, answers, callees, ways = [], [], {}, {}, {}, {}
    back = {y: x for x, y in phi.items()}
    definitions = {i: v[2] for i, v in c.items() if v[0] == "TypeDefinition"}
    for i, v in c.items():
        if v[0] != "Function" or i not in phi or phi[i] not in r or (not a.story and outside(v[2])):
            continue
        left = set() if a.story else outside(r[phi[i]][2]) - {"with_storage", "load", "store", "unreachable", *(["call"] if a.story else [])}  # reaching `unreachable` gives no result, so the claim still says what it should
        parameters, result = signature(v[2])
        row = {"id": i, "reference": phi[i], "path": v[1], "parameters": parameters, "result": result}
        if a.story:
            named = calls(v[2])
            theirs_by_name = [int(x) for x in re.findall(r"\bfunction (\d+)", plain(r[phi[i]][2]))]
            if len(named) != len(re.findall(r"\bcall\b", plain(v[2]).split("body = ")[1])):
                rows.append(row | {"status": "outside", "why": ["a call through a table or a pointer"]})
                continue
            if [phi.get(x) for _, x in named] != theirs_by_name:
                rows.append(row | {"status": "outside", "why": ["other callees in the reference's body, so one side has inlined some"]})
                continue
        if left:
            rows.append(row | {"status": "outside", "why": sorted(left)})
        elif a.typed or a.story or "parameter_count = 0" not in v[2] or result_type(result) is None or not all(q in INTS or q == "bool" for q in parameters):
            if not (a.typed or a.story):
                rows.append(row | {"status": "outside", "why": ["signature"]})
                continue
            types = Types(definitions)
            try:
                forms, concrete_result = typed(v[2], types)
                ids = {}
                for t in sorted(types.used):
                    size = tuple_size(c[t][2]) if c[t][1].startswith("generated_") else None
                    partner_id = TUPLES + size if size is not None else phi.get(t)
                    if partner_id is None:
                        raise Unsupported("a type without a partner")
                    ids[t] = partner_id
                    # Both functions are read with the compiler's definitions, so the reference's have to say the same. It builds tuples in.
                    if size is None and shape(c[t][2], int) != shape(r[partner_id][2], lambda x: back.get(x, -x)):
                        raise Unsupported("a type that the reference defines in another way")
            except Unsupported as e:
                rows.append(row | {"status": "outside", "why": ["signature", re.sub(r"\d{5,}", "#", str(e))]})
                continue
            typing[i] = (forms, concrete_result, ids)
            if a.story:
                try:
                    env = types.environment(v[2])
                    local = items(parse(field(v[2], "parameters"))) + items(parse(field(v[2], "variables")))
                    before = set(types.used)
                    answers[i] = {t: types.text(types.of(local[t], env)) for t, _ in named}
                    if types.used != before:
                        raise Unsupported("the type of an answer")  # it would need a definition that the statement lacks
                except Unsupported as e:
                    rows.append(row | {"status": "outside", "why": ["signature", re.sub(r"\d{5,}", "#", str(e))]})
                    continue
                callees[i] = {x: phi[x] for _, x in named} | {int(x): phi[int(x)] for x in re.findall(r"\bstatic_pointer (\d+)", plain(v[2])) if int(x) in phi}
                ways[i] = 1 + (0 if a.quick else len(followed(v[2], answers[i], True)))
            todo.append(row)
        else:
            todo.append(row)
    if a.only:
        todo = [t for t in todo if re.search(a.only, t["path"])]
    if a.skip:
        done = {q["id"] for q in map(json.loads, a.skip.read_text().splitlines()) if q["status"] == "proved"}
        todo = [t for t in todo if t["id"] not in done]
    if a.kind:
        todo = [t for t in todo if bool(t["parameters"]) == (a.kind == "functions")]
    if not a.wrong and a.sample and a.sample < len(todo):
        todo = random.Random(37).sample(todo, a.sample)

    order = [t["id"] for t in todo] + sorted({i for t in todo if t["id"] in typing for i in typing[t["id"]][2]})
    (a.out / "ids").write_text(" ".join(map(str, order)) + "\n")
    terms = subprocess.run([str(a.listing), "terms", str(a.out / "ids")], stdin=a.mir.open(), capture_output=True, text=True, check=True).stdout
    (a.out / "terms").write_text(terms)
    (src / "Lib.antt").write_text("")
    subprocess.run(["awk", "-v", "crates=Quoted-0.code", "-v", "terms=RattleGenerated.Terms", "-f", str(RATTLE_DIR / "bootstrap/recheck/quote.awk"), "terms"], cwd=a.out, check=True, capture_output=True)
    item, mods = {}, []
    for q in sorted(src.glob("Mir*.antt"), key=lambda q: int(q.stem[3:])):
        text = q.read_text()
        mods.append(f"Compiler{q.stem[3:]}")
        (src / f"{mods[-1]}.antt").write_text(text)
        for m in re.finditer(r"abbrev pub (item(\d+)) :", text):
            item[order[int(m[2]) - 1]] = (mods[-1], m[1])
        q.unlink()
    for extra in ("Crates", "Indices"):
        (src / f"{extra}.antt").unlink(missing_ok=True)
    wanted, where = {t["reference"] for t in todo}, {}
    for f in (a.work / "src").glob("Mir*.antt"):
        for m in re.finditer(r"of_code (\d+) ", f.read_text()):
            if int(m[1]) in wanted:
                where[int(m[1])] = f
    for f in set(where.values()):
        link = src / f"Reference{f.stem[3:]}.antt"
        link.unlink(missing_ok=True)
        link.symlink_to(f)
        mods.append(link.stem)
    for lib in ("RungA", "Promote", "Outcome", "Rename", "Story", "Answers", "Known"):
        (src / f"{lib}.antt").write_text((HERE / f"lib_{lib}.antt").read_text())
    larger = (HERE / "rung_b_Larger.antt").read_text()
    (src / "Given.antt").write_text("""from Prim.Native.Nat use ℕ
from RattleLanguage.Target use x86_64
from RattleLanguage.Types use Declarations
from std.List use []
from std.Option use Option, none, some
use RattleLanguage.Syntax as M

""" + larger[larger.index("-- The function that a lookup"):larger.index("abbrev pub mine")] + larger[larger.index("abbrev pub declarations"):larger.index("abbrev pub try_mine")])
    partner = {}
    if a.wrong:
        kind = lambda t: typing.get(t["id"]) or (t["parameters"], t["result"])
        for t in todo:
            same = [u for u in todo if kind(u) == kind(t) and u is not t and body_on_x86_64(c[u["id"]][2]) != body_on_x86_64(c[t["id"]][2])]
            partner[t["id"]] = random.Random(t["id"]).choice(same) if same else None
        todo = [t for t in todo if partner[t["id"]]]
        if a.sample and a.sample < len(todo):
            todo = random.Random(37).sample(todo, a.sample)
    texts = []
    for n, t in enumerate(todo):
        ref = partner[t["id"]]["reference"] if a.wrong else t["reference"]
        module, name = item[t["id"]]
        if t["id"] in typing:
            forms, concrete_result, ids = typing[t["id"]]
            names = {i: item[i] for i in ids}
            uses = "".join(f"from Build.{m} use {', '.join(sorted({x for mm, x in [*names.values(), (module, name)] if mm == m}))}\n" for m in sorted({m for m, _ in [*names.values(), (module, name)]}))
            keep = field(c[t["id"]][2], "terms").strip('"').split(".")[-1] != "nil"
            if a.story:
                texts.append(lambda way, t=t, ref=ref, name=name, uses=uses, x=(len(t["parameters"]), forms, concrete_result, ids, {i: n for i, (_, n) in names.items()}, keep, callees[t["id"]], ["refl", *followed(c[t["id"]][2], answers[t["id"]], keep)]): STORY_HEAD + uses
                             + f"from Build.Reference{where[ref].stem[3:]} use value as reference\n\n" + story_statement(t["path"] + (f" AGAINST {partner[t['id']]['path']}" if a.wrong else ""), name, f"{ref} reference.definitions", *x, way))
                continue
            texts.append(lambda proof, t=t, ref=ref, name=name, uses=uses, x=(forms, concrete_result, ids, {i: n for i, (_, n) in names.items()}, keep): TYPED_HEAD + uses
                         + f"from Build.Reference{where[ref].stem[3:]} use value as reference\n\n" + typed_statement(t["path"] + (f" AGAINST {partner[t['id']]['path']}" if a.wrong else ""), name, f"{ref} reference.definitions", *x, proof))
            continue
        head = (f"from Build.{module} use {name}\nfrom Build.Given use declarations, given\nfrom Build.Outcome use result_of\nfrom Build.Promote use promote, without_terms\n"
                f"from Build.Reference{where[ref].stem[3:]} use value as reference\nfrom Build.RungA use code_at\nfrom Prim.Native.Nat use ℕ\nfrom RattleIeee.Float use binary32, binary64\nfrom RattleIntegers.Integer use pos, ℤ\n"
                "from RattleLanguage.Types use scalar\nfrom RattleLanguage.Value use bool, fits, int\nfrom RattleSep.Proofs.Operators use fits-wrap\nfrom RattleLanguage.Options use is_some\nfrom std.Bool use Bool, false, true, ◌||◌\nfrom std.List use [], ◌∷◌\nfrom std.Option use Option, none\nfrom std.Path use refl, ◌≡◌\nuse RattleLanguage.Syntax as M\n\n")
        texts.append(lambda proof, head=head, t=t, ref=ref, name=name: head + statement(t["path"] + (f" AGAINST {partner[t['id']]['path']}" if a.wrong else ""), f"(without_terms {name})", f"{ref} reference.definitions", t["parameters"], result_type(t["result"]), proof))
    (src / "Lib.antt").write_text("".join(f"pub mod {m}\n" for m in ["RungA", "Promote", "Outcome", "Rename", "Story", "Given", "Answers", "Known", *mods, *(f"F{n}" for n in range(len(todo)))]))
    j = json.loads((a.work / "antt-project.json").read_text())
    gen = RATTLE_DIR / "logic/generated"
    j["mounts"] = {k: str(Path(v).resolve()) for k, v in j["mounts"].items()} | {"RattleGenerated": str(gen), "RattleSep": str(RATTLE_DIR / "logic/sep")}
    for k, v in json.loads((gen / "antt-project.json").read_text())["mounts"].items():
        j["mounts"].setdefault(k, str((gen / v).resolve()))
    (a.out / "antt-project.json").write_text(json.dumps(j, indent=1))

    def check(n: int) -> dict:
        t0, whys = time.time(), []
        for proof in range(ways[todo[n]["id"]]) if a.story else PROOFS[3:] if a.long else PROOFS[:3] if todo[n]["parameters"] else PROOFS[:1]:
            (src / f"F{n}.antt").write_text(texts[n](proof))
            cmd = ["/usr/bin/time", "-f", "peak %M", "timeout", str(a.timeout), str(ANTT), "check", *(["--step-limit", "2000000000"] if a.story else []), *(["--no-cache"] if a.fresh else []), f"src/F{n}.antt"]
            q = subprocess.run(cmd, cwd=a.out, capture_output=True, text=True)
            text = q.stdout + q.stderr
            (a.out / f"F{n}.{proof if a.story else PROOFS.index(proof)}.log").write_text(text)
            status = {0: "proved", 124: "timeout"}.get(q.returncode, "failed")
            if status == "proved":
                break
            error = re.search(r"^\S+: (\w+): (.*)", text, re.M)
            whys.append([status, *([error[1], error[2][:160]] if error else [])])
        peak = re.search(r"peak (\d+)", text)
        row = {"status": status, "proof": proof, "s": round(time.time() - t0, 1), "peak_mib": int(peak[1]) // 1024 if peak else None}
        return todo[n] | row | ({"against": partner[todo[n]["id"]]["path"]} if a.wrong else {}) | ({"why": whys} if status != "proved" else {})

    if todo:
        first = check(0)  # fills the cache for the rest
        with ThreadPoolExecutor(a.jobs) as pool:
            rows += [first, *pool.map(check, range(1, len(todo)))]
    (a.out / "results.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
    count = {}
    for x in rows:
        k = (x["status"], "constant" if not x["parameters"] else "with arguments")
        count[k] = count.get(k, 0) + 1
    for k, v in sorted(count.items()):
        print(v, *k)


if __name__ == "__main__":
    main()
