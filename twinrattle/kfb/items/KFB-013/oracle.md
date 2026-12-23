# KFB-013 oracle

Source: THREAT_MODEL_DETAILS.md line 303. Intended (Rust): the closure's parameter takes the argument's type
`&Box<u8>`, so `pick` runs at `&Box<u8>` (prints `2 `) and its result is coerced to `&u8` by `Deref`; exit status 7.
Rattle lets the expected result type `&u8` decide the parameter, coerces the argument instead, and runs `pick` at
`&u8` (prints `1 `). Expected detection: C ≠ X (stdout).
