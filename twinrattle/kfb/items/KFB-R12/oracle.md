# KFB-R12 oracle

Source: reference/README.md line 79.

Intended (Rust): `f64` has the loose comparison: exit 1.
Rattle, by the quote: `PartialOrd` is the trait with laws, which `f64` lacks, so the call is refused.
Expected detection: R≠C.
