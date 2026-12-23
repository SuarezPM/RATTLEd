# KFB-030 oracle

Source: THREAT_MODEL_DETAILS.md line 320. Intended (Rust): each `f.write_str` in the `Display` impl reaches the
writer, so `Counter::write_str` runs 3 times: exit status 3. Rattle gathers the impl's output whole and hands the
writer one piece: exit status 1. Expected detection: C ≠ X.
