# KFB-052 oracle

Source: THREAT_MODEL_DETAILS.md line 342.

Intended (Rust): the type has its doc in all three forms, so the first rule matches each time: exit 111.
Rattle, by the quote: a doc can be missed, so the second rule matches: some digit is 2.
Expected detection: C≠X.
