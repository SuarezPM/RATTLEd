# KFB-028 oracle

Source: THREAT_MODEL_DETAILS.md line 318.

Intended (Rust): each call by value copies the closure, so its counter starts again: exit 1.
Rattle, by the quote: it keeps its state between calls: exit 2.
Expected detection: C≠X.
