"""TR-T023 `gap:float` (TR-R5): deterministic f32/f64 arithmetic that avoids NaN, printed as bit patterns (`to_bits`), so
C, I and X must agree bit for bit. Values stay finite: operands are moderate constants, divisors are constants in [1, 16],
there are no square roots of negatives and no inf - inf. Casts go between f32, f64 and integers (saturating `as`), and
some literals sit in blocks under a cast (a reference known fault: a cast's type doesn't reach a literal in a block)."""
import random

from .say import SAY_C


def _const(r: random.Random, ty: str) -> str:
    v = r.choice([r.uniform(-1000, 1000), r.uniform(-1, 1), float(r.randint(-50, 50)), r.choice([0.1, 0.5, 1e-3, 3.25, 1e10, -2.5e-7])])
    return f"({v!r}{ty})"


def _expr(r: random.Random, ty: str, depth: int) -> str:
    if depth == 0 or r.random() < 0.25:
        k = r.randrange(4)
        if k == 0:
            return _const(r, ty)
        if k == 1:
            return f"({{ {r.randint(-100, 100)}.5 }} as {ty})"  # a literal in a block, typed only by the cast
        if k == 2:
            other = "f32" if ty == "f64" else "f64"
            return f"({_expr(r, other, depth - 1 if depth else 0)} as {ty})"
        return f"(({r.randint(-100000, 100000)}i64) as {ty})"
    a, b = _expr(r, ty, depth - 1), _expr(r, ty, depth - 1)
    k = r.randrange(9)
    if k == 0:
        return f"({a} + {b})"
    if k == 1:
        return f"({a} - {b})"
    if k == 2:
        return f"({a} * {b})"
    if k == 3:
        return f"({a} / ({r.randint(1, 16)}.0{ty}))"
    if k == 4:
        return f"{a}.min({b})"
    if k == 5:
        return f"{a}.max({b})"
    if k == 6:
        return f"{a}.abs()"
    if k == 7:
        return f"{a}.mul_add({_const(r, ty)}, {b})"
    return f"(-{a})"


def generate(seed: int) -> str:
    r = random.Random(seed)
    lines = []
    for i in range(r.randint(10, 24)):
        ty = r.choice(["f32", "f64"])
        e = _expr(r, ty, r.randint(1, 4))
        lines.append(f"    let x{i}: {ty} = {e};")
        lines.append(f"    say(\"x{i}\", x{i}.to_bits() as u64);")
        if r.random() < 0.3:
            it = r.choice(["i32", "u8", "i64", "u32"])
            lines.append(f"    say(\"c{i}\", (x{i} as {it}) as i64 as u64);")
        lines.append(f"    acc = acc.wrapping_add(x{i}.to_bits() as u64);")
    return (f"// gap:float seed {seed} (twinrattle/gens/float.py)\n" + SAY_C + "\nfn main() -> u8 {\n    let mut acc: u64 = 0;\n"
            + "\n".join(lines) + "\n    say(\"acc\", acc);\n    (acc % 251) as u8\n}\n")
