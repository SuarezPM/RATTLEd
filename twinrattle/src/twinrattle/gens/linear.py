"""TR-T022 `gap:linear` (TR-R5): Rattle's linear types — structs and enums without `Drop` that must be consumed exactly
once — moved through functions, branches and loops, consumed by patterns naming every field, mixed with `Drop`
fields, plus `Drop` values whose destructors print, so drop order is part of the trace.

A program is correct by construction: the generator keeps the set of live linear variables and every path consumes each
exactly once; the remainder is consumed at the end. The Rust-dialect source runs under C as is and, with `main`'s
result made the exit status, under rustc (X), where linear types are merely affine."""
import random

from .say import SAY_C

HEADER = SAY_C + '''
struct L { tag: u32 }

struct Pair { a: L, b: L }

enum E { One(L), Two(L, L), Zero(u32) }

struct D { tag: u32 }

impl Drop for D {
    fn drop(&mut self) {
        say("drop", self.tag as u64);
    }
}

// A linear struct with a `Drop` field: its pattern moves the `L` out and lets the `D` drop at the end of scope.
struct M { l: L, d: D }

fn take(l: L) -> u32 {
    let L { tag } = l;
    say("take", tag as u64);
    tag
}

fn split(p: Pair) -> u32 {
    let Pair { a, b } = p;
    take(b).wrapping_mul(3).wrapping_add(take(a))
}

fn eat(e: E) -> u32 {
    match e {
        E::One(l) => take(l),
        E::Two(x, y) => take(x).wrapping_mul(7).wrapping_add(take(y)),
        E::Zero(n) => n,
    }
}

fn open(m: M) -> u32 {
    let M { l, d } = m;
    say("open", d.tag as u64);
    take(l)
}

fn pass(l: L) -> L {
    say("pass", 0);
    l
}
'''


def generate(seed: int) -> str:
    r = random.Random(seed)
    live: list[str] = []
    body: list[str] = []
    n = [0]

    def fresh() -> str:
        n[0] += 1
        return f"v{n[0]}"

    def tag() -> int:
        return r.randrange(1000)

    def new_l():
        v = fresh()
        body.append(f"    let {v} = L {{ tag: {tag()} }};")
        live.append(v)

    def pop() -> str:
        return live.pop(r.randrange(len(live)))

    for _ in range(r.randint(8, 20)):
        k = r.randrange(10)
        if k <= 2 or len(live) < 2:
            new_l()
        elif k == 3:
            body.append(f"    total = total.wrapping_add(take({pop()}));")
        elif k == 4:
            v = pop()
            body.append(f"    if total % {r.randint(2, 5)} == 0 {{ total = total.wrapping_add(take({v})); }} "
                        f"else {{ total = total.wrapping_add(take(pass({v}))).wrapping_add(1); }}")
        elif k == 5:
            a, b = pop(), pop()
            body.append(f"    total = total.wrapping_add(split(Pair {{ a: {a}, b: {b} }}));")
        elif k == 6:
            a = pop()
            if live and r.random() < 0.5:
                b = pop()
                body.append(f"    total = total.wrapping_add(eat(E::Two({a}, {b})));")
            else:
                body.append(f"    total = total.wrapping_add(eat(E::One({a})));")
            body.append(f"    total = total.wrapping_add(eat(E::Zero({tag()})));")
        elif k == 7:
            body.append(f"    for i in 0..{r.randint(1, 4)}u32 {{ let t = L {{ tag: i.wrapping_add({tag()}) }}; "
                        f"total = total.wrapping_add(take(t)); }}")
        elif k == 8:
            tags = [tag() for _ in range(r.randint(1, 3))]
            ds = " ".join(f"let d{j} = D {{ tag: {t} }};" for j, t in enumerate(tags))
            body.append(f"    {{ {ds} say(\"scope\", {len(tags)}); }}")
        else:
            body.append(f"    total = total.wrapping_add(open(M {{ l: {pop()}, d: D {{ tag: {tag()} }} }}));")
    while live:
        body.append(f"    total = total.wrapping_add(take({live.pop()}));")
    return (f"// gap:linear seed {seed} (twinrattle/gens/linear.py)\n" + HEADER +
            "\nfn main() -> u8 {\n    let mut total: u32 = 0;\n" + "\n".join(body) +
            "\n    say(\"total\", total as u64);\n    (total % 251) as u8\n}\n")
