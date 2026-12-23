# KFB-035 oracle

Source: THREAT_MODEL_DETAILS.md line 325.

Intended (Rust): rustc refuses `println!` as ambiguous after a dependency's macro defines one.
Rattle, by the quote: the dependency's definition replaces it.
Expected detection: X-refuses.
