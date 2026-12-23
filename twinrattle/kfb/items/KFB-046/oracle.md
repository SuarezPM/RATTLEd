# KFB-046 oracle

Source: THREAT_MODEL_DETAILS.md line 336.

Intended (Rust): `let _ = *a.0` uses nothing, so the closure does not capture `a`, which drops at the end of the scope: closure gone, drop.
Rattle, by the quote: the closure captures `a`, which drops with it: drop, closure gone.
Expected detection: C≠X.
