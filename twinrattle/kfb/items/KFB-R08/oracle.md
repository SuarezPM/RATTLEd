# KFB-R08 oracle

Source: reference/README.md line 75.

Intended (Rust): `*const u8` is not `Send`, so the trait's method runs: exit 2.
Rattle, by the quote: every `Send` bound holds, so the inherent one runs: exit 1.
Expected detection: R≠C.
