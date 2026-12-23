# KFB-067 oracle

Source: THREAT_MODEL_DETAILS.md line 371.

Intended (Rust): `&N` of a constant is promoted, so the pointer stays valid: exit 7.
Rattle, by the quote: the constant can be a temporary, and the pointer dangles.
Expected detection: C≠X.
