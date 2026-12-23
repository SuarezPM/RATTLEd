# KFB-R10 oracle

Source: reference/README.md line 77.

Intended (Rust): a struct over an iterator and its item: exit 3.
Rattle, by the quote: it also needs `I::Item: Drop`, so the struct is refused.
Expected detection: R≠C.
