# KFB-064 oracle

Source: THREAT_MODEL_DETAILS.md line 361.

Intended (Rust): a `Vec` with room is not a constant, so rustc refuses.
Rattle, by the quote: `T` counts as having no size, so the block passes, and both arrays' elements share one buffer.
Expected detection: X-refuses.
