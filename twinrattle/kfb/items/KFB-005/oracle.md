# KFB-005 oracle

Source: THREAT_MODEL_DETAILS.md line 295.

Intended (Rust): both pointers name one constructor and compare equal in the rustc build: exit 1 (Rust leaves function addresses unspecified).
Rattle, by the quote: they are unequal: exit 0.
Expected detection: C≠X.
