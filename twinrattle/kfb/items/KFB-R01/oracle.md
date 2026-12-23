# KFB-R01 oracle

Source: reference/README.md line 68.

Intended (Rust): `u8` needs no drop: exit 0.
Rattle, by the quote: `needs_drop` is always true: exit 1.
Expected detection: R≠C.
