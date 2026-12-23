"""TR-T025 `gap:library` (TR-R5): calls into core/alloc/std with less usual lookups — through `Deref` (`Box<Vec<_>>`),
`AsRef`, methods on references vs values, iterator adapters and `collect`, `String`/`&str` methods, `Option`/`Result`
combinators, sorting and dedup."""
import random

from .say import SAY_C

HEADER = SAY_C + '''
fn total<T: AsRef<[u32]>>(t: T) -> u32 { t.as_ref().iter().fold(0u32, |a, b| a.wrapping_add(*b)) }

fn len_of<S: AsRef<str>>(s: S) -> usize { s.as_ref().len() }
'''


def generate(seed: int) -> str:
    r = random.Random(seed)
    lines = []
    vec = lambda: "vec![" + ", ".join(str(r.randrange(100)) for _ in range(r.randint(0, 6))) + "]"
    word = lambda: '"' + "".join(r.choice("abcxyz ") for _ in range(r.randint(0, 8))) + '"'
    for i in range(r.randint(6, 16)):
        k = r.randrange(8)
        if k == 0:
            lines.append(f"    let b{i}: Box<Vec<u32>> = Box::new({vec()}); say(\"len{i}\", b{i}.len() as u64); say(\"first{i}\", b{i}.first().copied().unwrap_or(9999) as u64); acc = acc.wrapping_add(total(&**b{i}));")
        elif k == 1:
            lines.append(f"    let v{i}: Vec<u32> = {vec()}; let t{i} = total(&v{i}) ^ total(v{i}.clone()); say(\"asref{i}\", t{i} as u64); acc = acc.wrapping_add(t{i});")
        elif k == 2:
            lines.append(f"    let v{i}: Vec<u32> = {vec()}; let m{i}: Vec<u32> = v{i}.iter().map(|x| x * {r.randint(1, 5)}).filter(|x| x % {r.randint(2, 4)} != 0).collect(); for e in &m{i} {{ say(\"iter{i}\", *e as u64); }} acc = acc.wrapping_add(m{i}.len() as u32);")
        elif k == 3:
            lines.append(f"    let s{i} = String::from({word()}); let u{i} = s{i}.to_uppercase(); for c in u{i}.bytes() {{ say(\"up{i}\", c as u64); }} say(\"trim{i}\", s{i}.trim().len() as u64); say(\"len{i}\", len_of(&s{i}) as u64); acc = acc.wrapping_add(u{i}.len() as u32);")
        elif k == 4:
            lines.append(f"    let o{i}: Option<u32> = if {r.randrange(2)} == 1 {{ Some({r.randrange(100)}) }} else {{ None }}; let q{i} = o{i}.map(|x| x + 1).unwrap_or({r.randrange(9)}); say(\"opt{i}\", q{i} as u64); acc = acc.wrapping_add(q{i});")
        elif k == 5:
            lines.append(f"    let mut v{i}: Vec<u32> = {vec()}; v{i}.sort(); v{i}.dedup(); v{i}.reverse(); for e in &v{i} {{ say(\"sort{i}\", *e as u64); }} acc = acc.wrapping_add(v{i}.iter().copied().max().unwrap_or(0));")
        elif k == 6:
            lines.append(f"    let r{i}: Result<u32, u32> = \"{r.randrange(1000)}\".parse::<u32>().map_err(|_| 0); match r{i} {{ Ok(v) => say(\"ok{i}\", v as u64), Err(e) => say(\"err{i}\", e as u64) }} acc = acc.wrapping_add(r{i}.unwrap_or(1));")
        else:
            lines.append(f"    let w{i} = {word()}; let n{i} = w{i}.split(' ').filter(|p| !p.is_empty()).count(); say(\"split{i}\", n{i} as u64); acc = acc.wrapping_add(n{i} as u32);")
    return (f"// gap:library seed {seed} (twinrattle/gens/library.py)\n" + HEADER + "\nfn main() -> u8 {\n    let mut acc: u32 = 0;\n"
            + "\n".join(lines) + "\n    say(\"acc\", acc as u64);\n    (acc % 251) as u8\n}\n")
