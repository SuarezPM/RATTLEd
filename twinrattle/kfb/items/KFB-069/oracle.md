# KFB-069 oracle

Source: THREAT_MODEL_DETAILS.md line 373.

Intended (Rust): the index runs first and the access then reads the new buffer: exit 9.
Rattle, by the quote: the access uses the old length: trap.
Expected detection: C≠X.
