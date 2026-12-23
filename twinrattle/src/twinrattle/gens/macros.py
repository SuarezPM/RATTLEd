"""TR-T025 `gap:macros` (TR-R5): `macro_rules!` with `expr`, `ident` and `tt` fragments, repetitions, recursion,
hygiene (a macro's own local shadows nothing outside) and definitions used after they appear."""
import random

from .say import SAY_C

HEADER = SAY_C + '''
macro_rules! twice { ($e:expr) => { ($e).wrapping_mul(2) }; }

macro_rules! sum { () => { 0u32 }; ($h:expr $(, $t:expr)*) => { ($h as u32).wrapping_add(sum!($($t),*)) }; }

macro_rules! make { ($name:ident, $v:expr) => { let $name: u32 = $v; }; }

macro_rules! hyg { ($e:expr) => {{ let x = 1000u32; ($e).wrapping_add(x) }}; }

macro_rules! count { () => { 0u32 }; ($_h:tt $($t:tt)*) => { 1u32 + count!($($t)*) }; }

macro_rules! pair { ($a:expr => $b:expr) => { ($a, $b) }; }
'''


def generate(seed: int) -> str:
    r = random.Random(seed)
    lines = []
    for i in range(r.randint(6, 16)):
        k = r.randrange(6)
        n = lambda: str(r.randrange(1000))
        if k == 0:
            lines.append(f"    let t{i} = twice!({n()}u32 + {n()}); say(\"twice{i}\", t{i} as u64); acc = acc.wrapping_add(t{i});")
        elif k == 1:
            args = ", ".join(n() for _ in range(r.randint(0, 6)))
            lines.append(f"    let s{i} = sum!({args}); say(\"sum{i}\", s{i} as u64); acc = acc.wrapping_add(s{i});")
        elif k == 2:
            lines.append(f"    make!(m{i}, {n()}u32 * 3); say(\"make{i}\", m{i} as u64); acc = acc.wrapping_add(m{i});")
        elif k == 3:
            lines.append(f"    let x = {n()}u32; let h{i} = hyg!(x + 1); say(\"x{i}\", x as u64); say(\"hyg{i}\", h{i} as u64); acc = acc.wrapping_add(h{i});")
        elif k == 4:
            toks = " ".join(r.choice(["a", "+", "1", "(b c)", "[d]", ";", "=>"]) for _ in range(r.randint(0, 9)))
            lines.append(f"    let c{i} = count!({toks}); say(\"count{i}\", c{i} as u64); acc = acc.wrapping_add(c{i});")
        else:
            lines.append(f"    let p{i} = pair!({n()}u32 => {n()}u32); say(\"pa{i}\", p{i}.0 as u64); say(\"pb{i}\", p{i}.1 as u64); acc = acc.wrapping_add(p{i}.0 ^ p{i}.1);")
    return (f"// gap:macros seed {seed} (twinrattle/gens/macros.py)\n" + HEADER + "\nfn main() -> u8 {\n    let mut acc: u32 = 0;\n"
            + "\n".join(lines) + "\n    say(\"acc\", acc as u64);\n    (acc % 251) as u8\n}\n")
