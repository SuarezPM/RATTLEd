# KFB-062 oracle

Source: THREAT_MODEL_DETAILS.md line 359.

Intended (Rust): the borrow of `local` ends with the function, so the program is refused.
Rattle, by the quote: the lifetime in the named impl decides the associated type, and nothing checks it: the build accepts.
Expected detection: C≠X.
