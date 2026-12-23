# KFB-065 oracle

Source: THREAT_MODEL_DETAILS.md line 362.

Intended (Rust): a field of a pinned value that is not `Unpin` cannot be lent as `&mut`, so rustc refuses.
Rattle, by the quote: the dialect lends it: exit 4.
Expected detection: X-refuses.
