# KFB-037 oracle

Source: THREAT_MODEL_DETAILS.md line 327.

Intended (Rust): `builtin #` is not for a crate's macro, so rustc refuses.
Rattle, by the quote: the macro reaches the caller's `x`.
Expected detection: X-refuses.
