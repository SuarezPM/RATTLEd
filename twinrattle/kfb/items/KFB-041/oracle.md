# KFB-041 oracle

Source: THREAT_MODEL_DETAILS.md line 331. `let q = p as *const _;` with `p: *const u32`, then `q.read()`.
Intended (Rust 1.98): the target of `_` is not inferred from later code here; rustc rejects the program (E0282, type
annotations needed for `*const _`).
Rattle (C, 2026-12-20): accepts it, leaving `_` to later code, and the executable traps (SIGILL, signal 4) at run time
— the read gets a type that later code decided, as the item warns. Expected detection: X-refuses (Rattle runs what
rustc rejects); the trap is recorded in meta.json outcomes.
