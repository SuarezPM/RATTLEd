# KFB-029 oracle

Source: THREAT_MODEL_DETAILS.md line 319. Intended (Rust, rustc 1.98): for `let [.., a, b] = [1, 2, 3, 4]` the
unbound elements drop first, then `a` and `b` in that order: stdout `1 2 3 4 `. Rattle drops the variables from last
to first even after the `..`: `1 2 4 3 `. Expected detection: C ≠ X (stdout).
