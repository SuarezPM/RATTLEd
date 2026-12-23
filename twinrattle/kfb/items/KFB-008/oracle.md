# KFB-008 oracle

Source: THREAT_MODEL_DETAILS.md line 298.

Intended (Rust): the name `Debug` is `Clone` here, so `S` is `Clone`: exit 3.
Rattle, by the quote: the `Debug` derive runs, `S` has no `clone`, and the build refuses.
Expected detection: C-refuses.
