# KFB-017 oracle

Source: THREAT_MODEL_DETAILS.md line 307.

Intended (Rust): `Two` is the impl of `Name` for `T`, so both calls run it: exit 22.
Rattle, by the quote: the bound `bool: Run<T>` still runs the default: exit 12.
Expected detection: C≠X.
