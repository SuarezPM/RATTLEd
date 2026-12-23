"""TR-T037: the types of the compiler's MIR as Rattle's semantics makes them concrete, and every form of value that they have.
Only statements are made with this. If it were wrong, a value would be ill-typed and its witness (`defined`) would fail."""
import itertools
import re

INTS = {"usize": "u64", "isize": "i64"}
SCALARS = {"unit", "bool", "raw_pointer", "non_null"}


class Unsupported(Exception):
    pass


def parse(text: str):
    """`((cons (int u64)) nil)` with quoted names → nested lists with an application flattened: ["cons", ["int", "u64"], "nil"]."""
    stack = [[]]
    for w in re.findall(r'"[^"]*"|[()]|[^\s()]+', text):
        if w == "(":
            stack.append([])
        elif w == ")":
            x = stack.pop()
            stack[-1].append(x[0] if len(x) == 1 else [*x[0], *x[1:]] if isinstance(x[0], list) else x)
        else:
            stack[-1].append(w.strip('"').split(".")[-1])
    x = stack[0]
    return x[0] if len(x) == 1 else [*x[0], *x[1:]] if isinstance(x[0], list) else x


def items(x) -> list:
    out = []
    while x != "nil":
        if not (isinstance(x, list) and x[0] == "cons" and len(x) == 3):
            raise Unsupported(f"list {x}")
        out.append(x[1])
        x = x[2]
    return out


def field(text: str, name: str) -> str:
    return re.search(rf"\b{name} = ([^;}}]*)", text)[1].strip()


class Types:
    def __init__(self, definitions: dict[int, str]):
        self.definitions, self.used = definitions, set()

    def term(self, t, env: list):
        if t[0] == "type_term":
            return self.of(t[1], env)
        if t[0] == "named_term":
            arguments = tuple(env[int(k)] for k in items(t[2]))
            for a in arguments:
                if isinstance(a, Unsupported):
                    raise a
            return ("instance", int(t[1]), arguments)
        if t[0] == "const_term":
            return ("const", int(t[1]))
        raise Unsupported(t[0])

    def environment(self, text: str, arguments=()) -> list:
        if int(field(text, "parameter_count")) != len(arguments):
            raise Unsupported("generic")
        env = list(arguments)
        for t in items(parse(field(text, "terms"))):
            try:
                env.append(self.term(t, env))
            except Unsupported as e:
                env.append(e)  # harmless until it is used
        return env

    def of(self, ty, env: list):
        if isinstance(ty, str):
            if ty in INTS:
                return ("scalar", "int", INTS[ty])
            if ty in SCALARS:
                return ("scalar", ty)
        elif ty[0] in ("int", "float", "maybe_nan"):
            return ("scalar", *ty)
        elif ty[0] == "named":
            return ("instance", int(ty[1]), ())
        elif ty[0] == "generic":
            found = env[int(ty[1])]
            if isinstance(found, Unsupported):
                raise found
            return found
        raise Unsupported(str(ty))

    def text(self, c) -> str:
        """As a term of `Concrete`."""
        if c[0] == "scalar":
            return f"(scalar {self.scalar(c)})"
        if c[0] == "const":
            return f"(a_const {c[1]})"
        self.use(c[1])
        arguments = "no_args"
        for a in reversed(c[2]):
            arguments = f"(next_arg {self.text(a)} {arguments})"
        return f"(instance_of {c[1]} {arguments})"

    @staticmethod
    def scalar(c) -> str:
        return {"int": lambda: f"(M.int M.{c[2]})", "float": lambda: f"(M.float {c[2]})", "maybe_nan": lambda: f"(M.maybe_nan {c[2]})"}.get(c[1], lambda: f"M.{c[1]}")()

    def use(self, i: int) -> None:
        """A type and all that its definition names, since a layout needs them."""
        if i in self.used:
            return
        if i not in self.definitions:
            raise Unsupported(f"no definition of {i}")
        self.used.add(i)
        for j in re.findall(r'\bnamed(?:_term)?"? (\d+)', self.definitions[i]):
            self.use(int(j))

    def variants(self, c) -> list[list]:
        text = self.definitions[c[1]]
        if "valid = some" in text or not re.search(r'valid = (?:"[\w.]*\.)?none', text):
            raise Unsupported("a type with a valid range")
        env = self.environment(text, c[2])
        return [[self.of(f, env) for f in items(v)] for v in items(parse(field(text, "variants")))]

    def values(self, c) -> list[tuple[str, tuple]]:
        """Each form of a value: its text, with `@` for each variable, and the variables' kinds."""
        if c[0] == "scalar":
            kind = c[1]
            if kind == "bool":
                return [("(bool true)", ()), ("(bool false)", ())]
            if kind == "unit":
                return [("unit", ())]
            if kind == "int":
                return [(f"(int M.{c[2]} @)", (("int", c[2]),))]
            if kind == "float":
                return [(f"(float {c[2]} @)", (("float", c[2]),))]
            if kind == "maybe_nan":
                return [(f"(maybe_nan {c[2]} none)", ()), (f"(maybe_nan {c[2]} (some @))", (("number", c[2]),))]
            return [("(ptr (record { address = @; provenance = @ }))", ((kind, ""), ("provenance", "")))]
        if c[0] != "instance":
            raise Unsupported(c[0])
        self.use(c[1])
        out = []
        for n, fields in enumerate(self.variants(c)):
            for forms in itertools.product(*(self.values(f) for f in fields)):
                values = "no_values"
                for text, _ in reversed(forms):
                    values = f"(next_value {text} {values})"
                out.append((f"(aggregate {self.text(c)} {n} {values})", tuple(k for _, ks in forms for k in ks)))
                if len(out) > 16:
                    raise Unsupported("many forms")
        return out


BINDER = {"int": "ℤ", "provenance": "Provenance"}


def hypotheses(kind: tuple[str, str], name: str) -> list[str]:
    what, ty = kind
    if what == "int":
        return [f"fits M.{ty} {name} ≡ true"]
    if what in ("float", "number"):
        return [f"is_pattern {ty} {name} ≡ true", *([f"nan_bits {ty} {name} ≡ false"] if what == "number" else [])]
    if what == "provenance":
        return []
    return [*([f"leb 1 {name} ≡ true"] if what == "non_null" else [f"leb 0 {name} ≡ true"]), f"ltb {name} (256 ^ 8) ≡ true"]


def sample(kind: tuple[str, str], k: int) -> str:
    return {"int": f"(pos {k})", "provenance": "no_provenance"}.get(kind[0], str(8 * k + 8) if kind[0] in ("raw_pointer", "non_null") else str(k))


def curried(text: str) -> str:
    """The reference writes `a ∷ b ∷ []`, and the compiler's side `cons a (cons b nil)`. This makes the first the second."""
    text = text.replace("M.", "").replace("[]", " nil ")
    tokens = re.findall(r"[()∷]|[^\s()∷]+", text)

    def group(i: int) -> tuple[str, int]:
        words, out = [], []
        while i < len(tokens) and tokens[i] != ")":
            if tokens[i] == "(":
                inner, i = group(i + 1)
                words.append(f"({inner})")
            elif tokens[i] == "∷":
                out.append(" ".join(words))
                words = []
            else:
                words.append(tokens[i])
            i += 1
        last = " ".join(words)
        for x in reversed(out):
            last = f"cons ({x}) ({last})"
        return last, i

    return group(0)[0]


def shape(text: str, new_id) -> tuple:
    """What a type's definition says, with each term in place and ids by `new_id`: equal for two sides if they define one type."""
    def named(c):
        return (c[0], new_id(c[1]), tuple(named(a) for a in c[2])) if c[0] == "instance" else c

    count = int(field(text, "parameter_count"))
    get = lambda name: parse(curried(field(text, name)) if "∷" in field(text, name) or "[]" in field(text, name) else field(text, name))
    t, env = Types({}), [("parameter", k) for k in range(count)]
    for x in items(get("terms")):
        try:
            env.append(t.term(x, env))
        except Unsupported as e:
            env.append(e)
    fields = [[named(t.of(f, env)) for f in items(v)] for v in items(get("variants"))]
    rest = text[text.index("repr = "):]
    rest = re.sub(r"\bM\.|\"(?:[\w.]*\.)?|\"", "", rest).replace("[]", "nil").replace(";", " ; ").replace("}", " } ")
    return count, fields, " ".join(rest.split()).replace("; }", "}")
