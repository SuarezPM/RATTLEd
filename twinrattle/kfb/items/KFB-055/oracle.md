# KFB-055 oracle

Source: THREAT_MODEL_DETAILS.md line 345.

Intended (Rust): a clause about a type with no parameter is no hint, so the literal is an `i32`: exit 4.
Rattle, by the quote: the clause decides that the literal is a `u64`: exit 8.
Expected detection: C≠X.
