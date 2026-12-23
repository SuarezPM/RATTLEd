# KFB-R09 oracle

Source: reference/README.md line 76.

Intended (Rust): the derive asks for `T::Item: Clone`, so the clone compiles: exit 3.
Rattle, by the quote: the derived impl has no such bound, so its body is refused.
Expected detection: R≠C.
