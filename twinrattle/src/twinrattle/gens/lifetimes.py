"""TR-T025 `gap:lifetimes` (TR-R5): explicit lifetime parameters, structs holding references, reborrows of `&mut`,
and `'static` promotion of constant expressions (`Typing/Promotion`). Templates are well-typed; numbers are random."""
import random

from .say import SAY_C

HEADER = SAY_C + '''
fn longest<'a>(x: &'a [u32], y: &'a [u32]) -> &'a [u32] {
    if x.len() >= y.len() { x } else { y }
}

struct Holder<'a> { s: &'a [u32], k: u32 }

impl<'a> Holder<'a> {
    fn first(&self) -> u32 { if self.s.is_empty() { self.k } else { self.s[0].wrapping_add(self.k) } }
    fn rest(&self) -> &'a [u32] { if self.s.is_empty() { self.s } else { &self.s[1..] } }
}

fn bump(v: &mut Vec<u32>, by: u32) { for x in v.iter_mut() { *x = x.wrapping_add(by); } }

fn pick<'a, 'b>(x: &'a u32, _y: &'b u32) -> &'a u32 { x }
'''


def _vec(r: random.Random) -> str:
    return "vec![" + ", ".join(str(r.randrange(1000)) for _ in range(r.randint(0, 5))) + "]"


def generate(seed: int) -> str:
    r = random.Random(seed)
    lines = []
    for i in range(r.randint(6, 14)):
        k = r.randrange(6)
        if k == 0:
            lines.append(f"    let a{i}: Vec<u32> = {_vec(r)}; let b{i}: Vec<u32> = {_vec(r)};")
            lines.append(f"    let l{i} = longest(&a{i}, &b{i}); for e in l{i} {{ say(\"longest{i}\", *e as u64); }} acc = acc.wrapping_add(l{i}.len() as u32);")
        elif k == 1:
            lines.append(f"    let a{i}: Vec<u32> = {_vec(r)}; let h{i} = Holder {{ s: &a{i}, k: {r.randrange(100)} }};")
            lines.append(f"    let r{i} = h{i}.rest(); say(\"holder{i}\", h{i}.first() as u64); for e in r{i} {{ say(\"rest{i}\", *e as u64); }} acc = acc.wrapping_add(h{i}.first());")
        elif k == 2:
            lines.append(f"    let mut v{i}: Vec<u32> = {_vec(r)}; {{ let m{i} = &mut v{i}; bump(&mut *m{i}, {r.randrange(10)}); m{i}.push({r.randrange(50)}); }}")
            lines.append(f"    for e in &v{i} {{{{ say(\"bump{i}\", *e as u64); }}}} acc = acc.wrapping_add(v{i}.iter().sum::<u32>());")
        elif k == 3:
            n = [r.randrange(100) for _ in range(r.randint(1, 4))]
            lines.append(f"    let s{i}: &'static [u32] = &[{', '.join(map(str, n))}]; let c{i}: &'static u32 = &({r.randrange(100)} + {r.randrange(100)});")
            lines.append(f"    for e in s{i} {{ say(\"static{i}\", *e as u64); }} say(\"const{i}\", *c{i} as u64); acc = acc.wrapping_add(*c{i});")
        elif k == 4:
            lines.append(f"    let x{i}: u32 = {r.randrange(1000)}; let y{i}: u32 = {r.randrange(1000)}; let p{i} = pick(&x{i}, &y{i});")
            lines.append(f"    say(\"pick{i}\", *p{i} as u64); acc = acc.wrapping_add(*p{i});")
        else:
            lines.append(f"    let mut w{i} = {r.randrange(1000)}u32; {{ let a = &mut w{i}; let b = &mut *a; *b = b.wrapping_mul({r.randint(2, 9)}); }}")
            lines.append(f"    say(\"reborrow{i}\", w{i} as u64); acc = acc.wrapping_add(w{i});")
    return (f"// gap:lifetimes seed {seed} (twinrattle/gens/lifetimes.py)\n" + HEADER + "\nfn main() -> u8 {\n    let mut acc: u32 = 0;\n"
            + "\n".join(lines) + "\n    say(\"acc\", acc as u64);\n    (acc % 251) as u8\n}\n")
