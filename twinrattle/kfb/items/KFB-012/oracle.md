# KFB-012 oracle

Source: THREAT_MODEL_DETAILS.md line 302. `let v: Option<&u8> = Some(&w).map(|x| pick(x))` with `w: Box<u8>`.
Intended (Rust 1.98): the closure's result type comes from its body, `pick` runs at `&Box<u8>`, and the program is
rejected (E0308, `Option<&Box<u8>>` is not `Option<&u8>`). Rattle lets the expected type of `map`'s call reach the
closure's body, coerces the argument `x` to `&u8`, runs `pick` at `&u8` (prints `1 `) and exits 7.
Expected detection: X-refuses (Rattle runs what rustc rejects; the generic call ran at another type).
With an explicit `-> &u8` on the closure both compilers agree (tried 2026-12-20), so the divergence is the
expected type reaching the body.
