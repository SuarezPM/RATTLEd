# KFB-044 oracle

Source: THREAT_MODEL_DETAILS.md line 334.

Intended (Rust): `dbg!` moves the one value: one drop.
Rattle, by the quote: `dbg!` builds a second value: two drops.
Expected detection: C≠X.
