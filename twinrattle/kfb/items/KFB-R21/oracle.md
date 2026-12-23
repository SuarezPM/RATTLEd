# KFB-R21 oracle

Source: reference/README.md line 88.

Intended (Rust): the literal is an `f32`, rounded once and up: exit 1.
Rattle, by the quote: it is an `f64` first, which falls on the tie: exit 0.
Expected detection: R≠C.
