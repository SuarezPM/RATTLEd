# KFB-022 oracle

Source: THREAT_MODEL_DETAILS.md line 312.

Intended (Rust): `b.poll(..)` finds the inherent method of `F`: exit 1.
Rattle, by the quote: `Future::poll` runs: exit 2.
Expected detection: C≠X.
