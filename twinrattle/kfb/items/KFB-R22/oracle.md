# KFB-R22 oracle

Source: reference/README.md line 89.

Intended (Rust): the method with `impl Trait` runs: exit 1.
Rattle, by the quote: it is refused and gives way to the one behind `Deref`: exit 2.
Expected detection: R≠C.
