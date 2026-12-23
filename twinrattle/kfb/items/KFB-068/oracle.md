# KFB-068 oracle

Source: THREAT_MODEL_DETAILS.md line 372.

Intended (Rust): `b.y` reads the box that `b` holds now: exit 20.
Rattle, by the quote: it reads the old box: exit 2, or freed memory.
Expected detection: C≠X.
