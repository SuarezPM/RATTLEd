# KFB-003 oracle

Source: THREAT_MODEL_DETAILS.md line 293.

Intended (Rust): the derive asks for `T::Of<S<T>>: Clone`, which fails for `u8`, so `(&s).clone()` copies the reference: exit 8.
Rattle, by the quote: the derive leaves that bound out, so `s` itself is cloned: exit 2.
Expected detection: C≠X.
