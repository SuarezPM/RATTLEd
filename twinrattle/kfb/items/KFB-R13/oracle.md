# KFB-R13 oracle

Source: reference/README.md line 80.

Intended (Rust): the closure keeps its own type, whose size in the vtable is 0: exit 0.
Rattle, by the quote: it is a function pointer: exit 8 (vtables have no promised layout, so this reads the second word of three).
Expected detection: R≠C.
