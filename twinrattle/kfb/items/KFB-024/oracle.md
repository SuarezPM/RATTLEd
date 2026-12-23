# KFB-024 oracle

Source: THREAT_MODEL_DETAILS.md line 314. Intended (Rust): `dyn A` and `dyn A + Send` are distinct types, so on a
`&dyn A` the inherent method of `impl dyn A + Send` does not apply and the trait method `Which::which` of the impl for `&dyn A` runs (by autoref): 2. (Rattle refuses an impl for the unsized `dyn A` itself.)
Rattle treats them as one type and runs the inherent method: 1. Expected detection: C ≠ X.

The reproducer is in Rattle's Rust dialect (`case.rs`): the `.rt` dialect refuses an inherent impl on `dyn A + Send` ("this has no size"), and both dialects refuse a trait impl for a bare `dyn` ("not supported yet"), so `Which` is implemented for `&dyn A`.
