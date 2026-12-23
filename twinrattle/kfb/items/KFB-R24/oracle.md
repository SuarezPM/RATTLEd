# KFB-R24 oracle

Source: reference/README.md line 91.

Intended (Rust): the constant is promoted, so it stays valid: exit 7.
Rattle, by the quote: it stays on the stack and dangles.
Expected detection: R≠C.
