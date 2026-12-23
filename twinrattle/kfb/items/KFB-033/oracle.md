# KFB-033 oracle

Source: THREAT_MODEL_DETAILS.md line 323. Intended (Rust): the `Display` impl's `f.write_str("")` reaches the writer,
whose `write_str` is called once and fails, so `write!` returns `Err`: exit status 11. Rattle drops the empty text
before the writer: no call, `Ok`: exit status 0. Expected detection: C ≠ X.
