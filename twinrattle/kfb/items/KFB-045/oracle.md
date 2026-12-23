# KFB-045 oracle

Source: THREAT_MODEL_DETAILS.md line 335. Intended (Rust): the format string names `l`, so the `move` closure captures
it and `drop(f)` drops it: stdout `drop1 after `. Rattle's silent `core::assert!` does not use `l`, so the closure
captures nothing and `l` drops at the end of `main`: `after drop1 `. Expected detection: C ≠ X (stdout).

Dialect note: in Rattle's Rust dialect (`.rs`) `core::assert!` prints and captures like rustc (not reproduced there, tried 2026-12-20); the silent core macros of the item are those of the `.rt` dialect, where the case reproduces.
