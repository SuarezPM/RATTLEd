# KFB-010 oracle

Source: THREAT_MODEL_DETAILS.md line 300.

Intended (Rust): the crate is ambiguous: `1i32 == _` may be `PartialEq<i32>` or the dependency's `PartialEq<Marker>`, so rustc refuses.
Rattle, by the quote: the dependency's impl is out of reach, so inference settles on `i32`: exit 1.
Expected detection: X-refuses.
