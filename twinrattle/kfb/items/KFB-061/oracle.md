# KFB-061 oracle

Source: THREAT_MODEL_DETAILS.md line 358.

Intended (Rust): `String` is not `Copy`, so rustc refuses.
Rattle, by the quote: the impl meets its own bound, so any type passes as `Copy`.
Expected detection: X-refuses.
