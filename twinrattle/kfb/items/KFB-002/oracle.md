# KFB-002 oracle

Source: `rattle/rattle/docs/THREAT_MODEL_DETAILS.md` line 292 — "A derived `partial_cmp` calls `cmp`, and a derived
`clone` copies, even where `Ord` or `Copy` is derived in another attribute."

Intended (rustc 1.98): `partial_cmp` calls `cmp` only if both are derived in one attribute, so here it compares the fields
and `Outer(Rev(1)) < Outer(Rev(2))` is true; `Bump::clone` adds 1. Exit 111.
Rattle, Rust dialect, by the quote: `cmp` runs, which `Rev` reverses, and the clone copies. Exit 10.
Expected detection: C ≠ X.

Until 2026-12-22 this item measured the plain dialect and concluded the reverse of the quote: see the correction in notes.md.
