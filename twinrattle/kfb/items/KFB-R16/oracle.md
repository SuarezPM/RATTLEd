# KFB-R16 oracle

Source: reference/README.md line 83.

Intended (Rust): a packed struct has no padding: exit 5.
Rattle, by the quote: `repr(packed)` is ignored: exit 8.
Expected detection: R≠C.
