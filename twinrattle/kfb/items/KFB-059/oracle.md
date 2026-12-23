# KFB-059 oracle

Source: THREAT_MODEL_DETAILS.md line 356.

Intended (Rust): the borrow ends before its use, so rustc refuses.
Rattle, by the quote: the lifetime is lost in the signature, so the build accepts it.
Expected detection: X-refuses.
