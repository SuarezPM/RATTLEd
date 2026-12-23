# KFB-R19 oracle

Source: reference/README.md line 86.

Intended (Rust): the methods of the `dyn` are forwarded: exit 32.
Rattle, by the quote: stage 0 skips four of them, so the call is refused or the default runs.
Expected detection: R≠C.
