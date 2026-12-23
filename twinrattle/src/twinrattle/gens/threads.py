"""TR-T024 `gap:threads` (TR-R5, threads-lite): `std::thread::spawn` + `join`, `Arc<Mutex<u64>>` (unleveled), no borrowed
computed constants. Output is deterministic: threads print nothing, they return values that main prints in join order,
and the mutex only accumulates with wrapping (commutative) additions. In the Rust dialect (`.rs`), `lock()` and
`join()` return `Result`s as in Rust (only plain Rattle drops the `unwrap()`), so C and X share the source; `twin` only
makes `main`'s result the exit status."""
import random

from .say import SAY_C, SAY_X

REPEATS = 3  # the runner checks that C's stdout is the same across 3 runs


def _program(seed: int, rust: bool) -> str:
    r = random.Random(seed)
    u = ".unwrap()"
    lines = []
    nthreads = r.randint(2, 6)
    for t in range(nthreads):
        a, b, n = r.randrange(1, 1000), r.randrange(1, 1000), r.randint(1, 200)
        lines.append(f"    let m{t} = Arc::clone(&shared);")
        lines.append(f"    let h{t} = thread::spawn(move || {{\n"
                     f"        let mut x: u64 = {a};\n"
                     f"        for i in 0..{n}u64 {{ x = x.wrapping_mul({b}).wrapping_add(i); }}\n"
                     f"        let mut g = m{t}.lock(){u};\n"
                     f"        *g = g.wrapping_add(x);\n"
                     f"        x\n"
                     f"    }});")
    order = list(range(nthreads))
    r.shuffle(order)
    for t in order:
        lines.append(f"    let r{t}: u64 = h{t}.join(){u};")
        lines.append(f"    say(\"t{t}\", r{t});")
        lines.append(f"    acc = acc.wrapping_add(r{t});")
    return (f"// gap:threads seed {seed} (twinrattle/gens/threads.py)\nuse std::sync::{{Arc, Mutex}};\nuse std::thread;\n\n" + (SAY_X if rust else SAY_C) + "\n"
            f"fn {'rattle_main' if rust else 'main'}() -> u8 {{\n    let shared = Arc::new(Mutex::new(0u64));\n    let mut acc: u64 = 0;\n"
            + "\n".join(lines) + f"\n    let total = *shared.lock(){u};\n    say(\"shared\", total);\n    say(\"acc\", acc);\n"
            "    (total.wrapping_add(acc.rotate_left(7)) % 251) as u8\n}\n" + ("\nfn main() {\n    std::process::exit(rattle_main() as i32);\n}\n" if rust else ""))


def generate(seed: int) -> str:
    return _program(seed, rust=False)


def twin(seed: int) -> str:
    return _program(seed, rust=True)
