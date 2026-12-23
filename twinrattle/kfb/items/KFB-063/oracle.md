# KFB-063 oracle

Source: THREAT_MODEL_DETAILS.md line 360.

Intended (Rust): the second field is 7: exit 7.
Rattle, by the quote: the constant is laid out for another size, so the read goes past it.
Expected detection: C≠X.
