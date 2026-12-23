# KFB-056 oracle

Source: THREAT_MODEL_DETAILS.md line 346.

Intended (Rust): an impl of `DerefMove` outside the library is refused.
Rattle, by the quote: it is accepted for a `&dyn A` of an own trait: exit 0.
Expected detection: C≠X.
