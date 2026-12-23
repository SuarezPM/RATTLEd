# KFB-047 oracle

Source: THREAT_MODEL_DETAILS.md line 337.

Intended (Rust): the value was made with `Two`, so both methods run it: exit 22.
Rattle, by the quote: `m` gets the caller's impl, the default: exit 21.
Expected detection: C≠X.
