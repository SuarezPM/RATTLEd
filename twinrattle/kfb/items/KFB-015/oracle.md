# KFB-015 oracle

Source: THREAT_MODEL_DETAILS.md line 305.

Intended (Rust): the expected type `&u8` reaches the call, so its argument is coerced and T = u8: exit 1.
Rattle, by the quote: the call's result is coerced, T = W: exit 2.
Expected detection: C≠X.
