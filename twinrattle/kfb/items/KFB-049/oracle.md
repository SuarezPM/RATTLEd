# KFB-049 oracle

Source: THREAT_MODEL_DETAILS.md line 339.

Intended (Rust): in 2018 the closure captures all of `p`, so `p.1` is dropped with it, before `mark`: exit 12.
Rattle, by the quote: it captures `p.0` only, so `p.1` is dropped at the end of `main`'s block, after `mark`: exit 21.
Expected detection: C≠X.
