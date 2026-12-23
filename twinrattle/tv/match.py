"""TR-T034: Φ, which item of the compiler is which of the reference. Usage: match.py GRAPH.json OUT [WORK]

Paths decide, after the few forms that only one side writes are made alike (`common`). What several items share a path is
told apart by the impl that lists it, then by what its header names, and at last by order, which is recorded. Φ is a guess
that proofs check: a wrong pair makes an equality fail, and can't make a false one hold.
OUT gets phi.json, Phi.antt (the pairs as a table) and the report."""
import json
import re
import sys
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

REFERENCE_BUILT_IN = 1 << 32  # stage 0 numbers what it makes itself (tuples, `drop` of nothing) from here on


def common(path: str) -> str:
    """`a::impl-Drop-for-T::m` and `a::T::impl-Drop::m` are `a::_::m` in the reference, a promoted constant, a closure and a
    future are in the function that has them, and what the compiler makes for a future carries the function's name."""
    parts = re.sub(r"::(promoted-\d+|string-\d+|future|closure-\d+)(?=::|$)", "", path)
    parts = re.sub(r"::(?:[A-Z]\w*::)?(?:impl-[^:]*|Drop)(?=::|$)", "::_", parts)
    return parts


def key(v: list) -> tuple[str, str]:
    p = common(v[1])
    if v[0] in ("Function", "Impl") and re.search(r"::future|::closure-", v[1]):
        p = p.split("::_")[0]
    return v[0], p


def header(v: list, phi: dict) -> str:
    """What the header says apart from numbers of its own side: an id becomes its partner's if that is known."""
    t = re.sub(r'"[\w.]*\.(\w+)"', r"\1", v[2])
    t = t[:t.index("variables = ")] if "variables = " in t else t
    t = re.sub(r"\bM\.|[()\[\]∷]|\bcons\b|\bnil\b", " ", t)
    t = re.sub(r"\d{5,}", lambda m: f"#{phi[int(m[0])]}" if int(m[0]) in phi else "?", t)
    return " ".join(re.sub(r"generics = record \{.*?\};", " ", t).split())


def of_impl(v: list, items: dict[int, list], traits: dict[int, str]) -> str:
    """The trait's name and the types that an impl names, which both sides write in full."""
    if traits:
        trait = traits[int(re.search(r"trait = (\d+)", v[2])[1])].split("::")[-1]
    else:
        last = v[1].split("::")[-1]
        trait = re.sub(r"^impl-", "", last).split("-")[0]
    if re.search(r"::(future|closure-\d+)::", v[1]) or traits and not v[1].endswith("::_"):
        return trait  # what the language makes for a function's future: its type is built in for the reference
    named = [int(i) for i in re.findall(r'named_term"? (\d+)', v[2])]
    types = {common(items[i][1]) if items.get(i) and not items[i][1].startswith("generated_") else "tuple" for i in named}
    return " ".join([trait, *sorted(types), *(["array"] if "array_term" in v[2] else [])])


def content(v: list) -> tuple:
    """What a static holds: the numbers of its initial value, with ids of other items left out."""
    return _numbers(v[2])


@cache
def _numbers(text: str) -> tuple:
    initial = text[text.find("initial = "):] if "initial = " in text else text
    return tuple(n for n in re.findall(r"\b\d+\b", re.sub(r'\bgeneric"? \d+', "", initial)) if len(n) < 12)  # a type's index is the side's own


def methods(v: list) -> list[int]:
    m = re.search(r"methods = (.*)", v[2])
    return [i for i in v[3] if m and re.search(rf"\b{i}\b", m[1])] if v[0] == "Impl" else []


TUPLES = (1 << 64) + (1 << 34)


def tuple_size(text: str) -> int | None:
    """The number of fields if this is `(A, B, …)`: one variant, whose fields are the parameters in order."""
    m = re.search(r"parameter_count = (\d+)", text)
    fields = re.findall(r'generic"? (\d+)', text[text.index("variants = "):text.index("repr = ")])
    return int(m[1]) if m and fields == [str(k) for k in range(int(m[1]))] else None


def match(c: dict[int, list], r: dict[int, list], traits: dict[int, str], built_in: frozenset[int] = frozenset()) -> tuple[dict[int, int], dict[int, str]]:
    phi: dict[int, int] = {}
    how: dict[int, str] = {}
    taken: set[int] = set()

    def pair(a: int, b: int, why: str) -> None:
        if a in c and b in r and a not in phi and b not in taken and c[a][0] == r[b][0] and (c[a][0] != "Static" or content(c[a]) == content(r[b])):
            phi[a], how[a] = b, why
            taken.add(b)

    def groups():
        g = defaultdict(lambda: ([], []))
        for i, v in c.items():
            if i not in phi and v[0] != "Static":
                g[key(v)][0].append(i)
        for i, v in r.items():
            if i not in taken and v[0] != "Static":
                g[key(v)][1].append(i)
        return g

    def close():
        for a, b in list(phi.items()):
            for x, y in zip(methods(c[a]), methods(r[b]) if b in r else []):
                pair(x, y, "impl")

    # Statics first, by path and content. Two of one function that hold the same are paired in order: either pairing is right.
    held = defaultdict(lambda: ([], []))
    for side, items in enumerate((c, r)):
        for i, v in items.items():
            if v[0] == "Static":
                held[common(v[1]), content(v)][side].append(i)
    for a, b in held.values():
        if len(a) == len(b):
            for x, y in zip(sorted(a, key=lambda i: c[i][1]), sorted(b)):
                pair(x, y, "content")

    exact = defaultdict(lambda: ([], []))
    for side, items in enumerate((c, r)):
        for i, v in items.items():
            exact[v[0], v[1]][side].append(i)
    for a, b in exact.values():
        if len(a) == len(b) == 1:
            pair(a[0], b[0], "path")

    size = -1
    while size != len(phi):
        size = len(phi)
        for (kind, _), (a, b) in groups().items():
            if len(a) == len(b) == 1 and (kind != "Impl" or of_impl(c[a[0]], c, {}) == of_impl(r[b[0]], r, traits)):
                pair(a[0], b[0], "path")
        close()
        for a, b in groups().values():
            back = {y: x for x, y in phi.items()}
            ha, hb = defaultdict(list), defaultdict(list)
            for i in a:
                ha[of_impl(c[i], c, {}) if c[i][0] == "Impl" else header(c[i], {k: k for k in phi})].append(i)
            for i in b:
                hb[of_impl(r[i], r, traits) if r[i][0] == "Impl" else header(r[i], back)].append(i)
            for h in ha:
                if len(ha[h]) == len(hb.get(h, [])) == 1:
                    pair(ha[h][0], hb[h][0], "header")
        close()
    for i, v in c.items():  # a tuple's id says its size on the reference's side
        if v[0] == "TypeDefinition" and v[1].startswith("generated_") and (n := tuple_size(v[2])) is not None and TUPLES + n in built_in:
            phi[i], how[i] = TUPLES + n, "built in"
    return phi, how


def explain(v: list | None, i: int, side: str) -> str | None:
    if v is None or side == "reference" and i >= REFERENCE_BUILT_IN and v is None:
        return "built in: the reference makes its definition itself"
    if v[1].startswith("generated_"):
        return "a tuple's type, which the compiler names by its contents"
    if side == "compiler" and v[1].endswith("::drops_nothing"):
        return "the compiler's override of `Drop::drops_nothing`, which the reference leaves at the trait's default"
    if v[0] == "TypeDefinition" and re.search(r"::(future|closure-\d+)$", v[1]):
        return "a future's or a closure's type: built in for the reference"
    if re.search(r"(^|::)(_|impl-Drop[^:]*|Drop)(::drop)?$", v[1]) and (v[0] == "Function" and v[1].endswith("::drop") or "trait = " in v[2]):
        return "drop glue that only one side reaches: the other drops the parts in place, or sees that nothing is dropped. No partner, so the caller's proof has to unfold it"
    if v[1] == "core::future::Overlap":
        return "the compiler's marker in a future's layout"
    return None


def main(graph: str, out: str) -> int:
    g = json.load(open(graph))
    c, r = ({int(i): v for i, v in g[s].items()} for s in ("compiler", "reference"))
    phi, how = match({i: v for i, v in c.items() if v}, {i: v for i, v in r.items() if v}, {int(i): t for i, t in g["traits"].items()}, frozenset(i for i, v in r.items() if v is None))
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    left = [(s, i, v, explain(v, i, s)) for s, items, used in (("compiler", c, set(phi)), ("reference", r, set(phi.values()))) for i, v in items.items() if i not in used]
    n = {w: sum(x == w for x in how.values()) for w in ("path", "impl", "header", "order", "content", "built in")}
    fc = [i for i, v in c.items() if v and v[0] == "Function"]
    rep = {"compiler": len(c), "reference": len(r), "pairs": len(phi), "how": n, "functions": len(fc), "functions_paired": sum(i in phi for i in fc),
           "explained": dict(Counter(e for *_, e in left if e)), "unexplained": [(s, v[0], v[1]) for s, i, v, e in left if e is None],
           "by_order": [(c[a][1], r[phi[a]][1]) for a in phi if how[a] == "order"]}
    json.dump({"phi": {str(a): b for a, b in phi.items()}, "how": {str(a): w for a, w in how.items()}, "left": [(s, i, v and v[:2], e) for s, i, v, e in left]}, (o / "phi.json").open("w"), indent=1)
    (o / "Phi.antt").write_text("-- Generated by tv/match.py: (the compiler's id, the reference's), by kind.\nfrom Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n" + "".join(
        f"\nabbrev pub {name} : List (ℕ × ℕ)\n{name} =\n" + "".join(f"    ({a}, {b}) ∷  -- {c[a][1]}\n" for a, b in phi.items() if c[a][0] == kind) + "    []\n"
        for name, kind in (("functions", "Function"), ("types", "TypeDefinition"), ("impls", "Impl"), ("statics", "Static"), ("thread_locals", "ThreadLocal"))))
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    return bool(rep["unexplained"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
