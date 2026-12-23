# KFB-034 oracle

Source: THREAT_MODEL_DETAILS.md line 324. Intended (Rust): the closure captures `p` by unique borrow, so `&p` inside
it is the address of the variable `p` itself: equal addresses, exit status 1. Rattle: the closure holds its own
copy of `p`, so `&p` differs: exit status 0. Expected detection: C ≠ X.
