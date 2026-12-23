# KFB-007 oracle

Source: THREAT_MODEL_DETAILS.md line 297.

Intended (Rust): in edition 2024 the type of `f()?` falls back to `!`: exit 2.
Rattle, by the quote: it is `()`: exit 1.
Expected detection: C≠X.
