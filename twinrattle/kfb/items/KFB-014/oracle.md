# KFB-014 oracle

Source: THREAT_MODEL_DETAILS.md line 304.

Intended (Rust): the call result is coerced, so T = W: exit 25.
Rattle, by the quote: the expected type reaches the argument through the associated type, so T = u8: exit 15.
Expected detection: C≠X.
