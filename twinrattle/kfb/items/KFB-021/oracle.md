# KFB-021 oracle

Source: THREAT_MODEL_DETAILS.md line 311.

Intended (Rust): the constants are compared once, in order: K0 differs and K1 is equal, so `x` is the second field: exit 1.
Rattle, by the quote: the alternatives are tested twice, so another one can be bound, or the build traps.
Expected detection: C≠X.
