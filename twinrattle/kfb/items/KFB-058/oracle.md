# KFB-058 oracle

Source: THREAT_MODEL_DETAILS.md line 355.

Intended (Rust): the function's name borrows for `'a`, so it is not `'static` and rustc refuses.
Rattle, by the quote: it counts as `'static` though its result borrows, so a borrow of a dropped value gets out.
Expected detection: X-refuses.
