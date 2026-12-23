"""TR-T037: a proof that follows a function's body: a split at each branch, and at each call a case for what it may answer.
The text is a guess that AnTT checks: a wrong one is refused."""
from concrete import Unsupported, field, items, parse

SCALARS = {"(scalar M.bool)": "bool", "(scalar M.unit)": "unit", "(scalar M.non_null)": "non_null", "(scalar M.raw_pointer)": "raw_pointer",
           "(scalar (M.float binary32))": "float32", "(scalar (M.float binary64))": "float64"} | {f"(scalar (M.int M.{t}))": t for t in "u8 u16 u32 u64 u128 i8 i16 i32 i64 i128".split()}
FORMS = {"bool": ("b", 0), "unit": ("", 0), "non_null": ("a p", 2), "raw_pointer": ("a p", 2), "float32": ("n", 1), "float64": ("n", 1)}
GIVEN = "types impls any locals"
LIMIT = 60  # leaves; a body with more isn't tried


def body(text: str):
    return parse(text[text.index("body = ") + 7:text.rindex("}")].rstrip("; "))


class Proof:
    def __init__(self, answer_types: list[str], known: set[int], leaf: str):
        self.answers, self.k, self.known, self.leaf, self.leaves = answer_types, 0, known, leaf, 0

    def end(self) -> str:
        self.leaves += 1
        if self.leaves > LIMIT:
            raise Unsupported("many ways through the body")
        return self.leaf

    def go(self, b, after: list, known: frozenset, calls: int) -> str:
        """`after` has what follows each open block, the innermost last; `known` the locals whose tests compute; `calls` how many
        calls came before on this way (they name the variables)."""
        while True:
            if b == "skip":
                if not after:
                    return self.end()
                b, after = after[-1], after[:-1]
                continue
            _, first, rest = b
            kind = first if isinstance(first, str) else first[0]
            if kind == "assign":
                known = known | {int(first[1])} if self.computes(first[2], known) else known - {int(first[1])}
                b = rest
            elif kind == "label":
                b = rest
            elif kind == "block":
                after, b = [*after, rest], first[1]
            elif kind == "exit":
                depth = int(first[1])
                b, after = after[-1 - depth], after[:-1 - depth]
            elif kind in ("return", "unreachable", "abort"):
                return self.end()
            elif kind == "cond":
                # What follows the `cond` follows each way, so it is put after it like a block that no `exit` counts.
                ways = [self.joined(x, rest) for x in first[2:4]]
                if self.is_known(first[1], known):
                    raise Unsupported("a branch on a constant")
                one, two = (self.go(w, after, known, calls) for w in ways)
                return f"split_same _ _ _ _ _ (λ _. {one}) (λ _. {two})"
            elif kind == "switch":
                return self.switch(first[2], rest, after, known, calls)
            elif kind == "call":
                return self.call(int(first[1]), rest, after, known, calls)
            else:
                raise Unsupported(kind)

    def joined(self, way, rest):
        return rest if way == "skip" else ["seq", way[1], self.joined(way[2], rest)]

    def is_known(self, operand, known) -> bool:
        return operand[0] == "constant" or int(operand[1]) in known

    def computes(self, value, known) -> bool:
        return isinstance(value, list) and value[0] == "operand" and self.is_known(value[1], known)

    def switch(self, arms, rest, after, known, calls) -> str:
        if arms[0] == "otherwise":
            return self.go(self.joined(arms[1], rest), after, known, calls)
        one = self.go(self.joined(arms[2], rest), after, known, calls)
        return f"split_same _ _ _ _ _ (λ _. {one}) (λ _. {self.switch(arms[3], rest, after, known, calls)})"

    def call(self, target: int, rest, after, known, calls) -> str:
        ty = self.answers[target]
        inner = self.go(rest, after, known - {target}, calls + 1)
        c = calls
        if ty not in SCALARS:
            return (f"asks_same _ _ _ λ v{c}. checked (is_of (declarations (known types) impls any locals) {ty} v{c}) (λ is{c}. simp is{c} ({inner}) steps 30000000) "
                    f"(λ is{c}. simp is{c} refl steps 30000000)")
        name = SCALARS[ty]
        variables, facts = FORMS.get(name, ("n", 1))
        binders = " ".join([f"{v}{c}" for v in variables.split()] + [f"is{c}{k}" for k in range(facts)])
        listed = ", ".join(f"is{c}{k}" for k in range(facts))
        good = f"λ {binders}. " if binders else ""
        good += f"simp ({listed}) ({inner}) steps 30000000" if facts else inner
        return f"asks_{name} (known types) impls any locals _ _ _ ({good}) (λ v{c} other{c}. simp other{c} refl steps 30000000)"


def proof(text: str, answer_types: dict[int, str], facts: str, tables: bool) -> list[str]:
    out = []
    for leaf in ("refl", "grind_qf"):
        inner = "asks_same _ _ _ λ _. " * (2 if tables else 1) + Proof(answer_types, set(), leaf).go(body(text), [], frozenset(), 0)
        out += [f"simp ({facts}) ({inner}) steps 30000000"] if facts else [inner]
    return out
