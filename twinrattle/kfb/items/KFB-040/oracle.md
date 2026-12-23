# KFB-040 oracle

Source: THREAT_MODEL_DETAILS.md line 330 (first half). Intended (Rust, rustc 1.98): for `let [a, _, b, _]` the
elements that no variable takes drop last-first, then the variables: stdout `4 2 3 1 `. Rattle drops the leftovers
from first to last: `2 4 3 1 `. Expected detection: C ≠ X (stdout). The second half of the item (a derived `==`
compares fields in their written order) has no observable difference from rustc, whose derive also compares in
declaration order, unless written order and declaration order can differ; not reproduced here.
