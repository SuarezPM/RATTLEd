# KFB-R20 oracle

Source: reference/README.md line 87.

Intended (Rust): both threads borrow one constant: exit 1 (Rust leaves the address unspecified).
Rattle, by the quote: each thread has its own: exit 0.
Expected detection: R≠C.
