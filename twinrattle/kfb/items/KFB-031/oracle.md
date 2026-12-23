# KFB-031 oracle

Source: THREAT_MODEL_DETAILS.md line 321. Intended (Rust): the closure's parameter types come from the call, `&A` and
`&B`, so `x < y` uses the user's `impl PartialOrd<B> for A` (always `Less`): true, exit status 1. Rattle gives `y`
the type of `x`, coerces `&b` to `&A` by `Deref`, and compares `A(5) < A(1)` with the derived order: false, exit 0.
Expected detection: C ≠ X.
