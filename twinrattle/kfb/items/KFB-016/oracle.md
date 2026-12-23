# KFB-016 oracle

Source: THREAT_MODEL_DETAILS.md line 306. Intended (Rust): a call through `dyn Iterator` dispatches to the type's own
`nth`, which returns 200. Rattle's `dyn` skips it and runs the provided `nth`, which calls `next` three times: 3.
Expected detection: C ≠ X.
