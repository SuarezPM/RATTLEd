# KFB-039 oracle

Source: THREAT_MODEL_DETAILS.md line 329.

Intended (Rust): the receiver is reborrowed before the argument runs, so `a` changes: exit 61 (the program is outside Rust's aliasing rules).
Rattle, by the quote: the method gets the new target: exit 16.
Expected detection: C≠X.
