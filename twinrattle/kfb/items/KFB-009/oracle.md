# KFB-009 oracle

Source: THREAT_MODEL_DETAILS.md line 299. Intended (Rust): `<&str>::len` names an associated function of the type
`&str`; `&str` has no inherent `len`, so it is `Name::len` of the impl for `&str`, which returns 99. Rattle runs
`str::len` of the target: 3. Expected detection: C ≠ X.
