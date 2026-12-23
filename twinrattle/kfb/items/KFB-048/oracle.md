# KFB-048 oracle

Source: THREAT_MODEL_DETAILS.md line 338.

Intended (Rust): the import overrides the default in its module: exit 3.
Rattle, by the quote: inside a default impl for `W<u8>` it is passed over: exit 10.
Expected detection: C≠X.
