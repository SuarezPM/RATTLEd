# KFB-042 oracle

Source: THREAT_MODEL_DETAILS.md line 332.

Intended (Rust): the closure moves `r` out, so it is `FnOnce` and drops `l` in its call: drop, after.
Rattle, by the quote: it reborrows `r`, so `l` drops at the end of the scope: after, drop.
Expected detection: C≠X.
