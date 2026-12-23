# KFB-023 oracle

Source: THREAT_MODEL_DETAILS.md line 313.

Intended (Rust): rustc refuses a constant that reads a mutable static.
Rattle, by the quote: it is accepted.
Expected detection: X-refuses.
