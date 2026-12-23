# KFB-053 oracle

Source: THREAT_MODEL_DETAILS.md line 343.

Intended (Rust): the call of `m!` is ambiguous, so rustc refuses.
Rattle, by the quote: one of the two runs with no message (here the newer: exit 2).
Expected detection: X-refuses.
