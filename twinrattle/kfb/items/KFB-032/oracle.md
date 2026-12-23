# KFB-032 oracle

Source: THREAT_MODEL_DETAILS.md line 322.

Intended (Rust): the argument is a `&[u8]`, so `AsRef<[u8]>` runs: exit 1.
Rattle, by the quote: the other impl runs: exit 2.
Expected detection: C≠X.
