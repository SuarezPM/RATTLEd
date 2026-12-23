# KFB-001 oracle

Source: THREAT_MODEL_DETAILS.md line 291 and tests/dialect/README.md, "Gotchas in lookup": "The library's extra
methods come before your trait's, as `try_push` on a `Vec` [does]".

Intended (Rust) behavior: `Vec` has no inherent `try_push`, so `v.try_push(7)` is the user's trait method, which
does not push: exit status 0. Rattle: the library's own `Vec::try_push` runs and pushes: exit status 1.
Expected detection: C ≠ X.
