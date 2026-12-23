# KFB-025 oracle

Source: THREAT_MODEL_DETAILS.md line 315. Intended (Rust): a 13-tuple has no `Default`, so the blanket
`impl<T: Default> Pick for T` does not apply to it; rustc 1.98 stops at that candidate and refuses the call (E0599: the method exists but its trait bounds are not
satisfied). Rattle gives the 13-tuple `Default`, so the blanket impl applies and the program runs: 1.
Expected detection: X-refuses (Rattle accepts and runs what rustc rejects).
