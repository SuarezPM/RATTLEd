# KFB-060 oracle

Source: THREAT_MODEL_DETAILS.md line 357.

Intended (Rust): a closure's borrow need not be `'static`, so rustc refuses.
Rattle, by the quote: a reference to the closure is taken to be short, so any borrow becomes `'static`.
Expected detection: X-refuses.
