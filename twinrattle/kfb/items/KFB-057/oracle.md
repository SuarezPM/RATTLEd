# KFB-057 oracle

Source: THREAT_MODEL_DETAILS.md line 354.

Intended (Rust): an index beyond the end panics (the twin writes `v[i]`, since Rust has no `vec::at`).
Rattle, by the quote: `vec::at` reads past the end: exit 1.
Expected detection: C≠X.
