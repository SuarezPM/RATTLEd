# KFB-051 oracle

Source: THREAT_MODEL_DETAILS.md line 341.

Intended (Rust): both sizes are of the same block for the same `T`: exit 1.
Rattle, by the quote: the size in the `const` block leaves `T` out: exit 0.
Expected detection: C≠X.
