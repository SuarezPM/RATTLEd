# KFB-043 oracle

Source: THREAT_MODEL_DETAILS.md line 333. Intended (Rust): the `None` alternative reads `o`'s discriminant, so the
`move` closure captures `o` and `drop(f)` drops it: stdout `drop1 after `. Rattle does not capture a value matched
only by `_ | None` (with `_` first), so `o` drops at the end of `main`: `after drop1 `. Expected detection: C ≠ X.
