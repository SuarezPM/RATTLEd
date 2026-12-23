# KFB-011 oracle

Source: THREAT_MODEL_DETAILS.md line 301.

Intended (Rust): `f` is ambiguous in the block, so rustc refuses.
Rattle, by the quote: the glob does not export it, so the outer `f` runs: exit 3.
Expected detection: X-refuses.
