# Attribution

The hosts in this folder are copied verbatim from `anthropics/rattle` at commit 3237c1496bb7566637d2bacf51c67d8c984d4e56
(`rattle/tests/programs/{separate/a, allowing/frugal, cat, set/tree, orders/sorted, quadratic/roots}`),
Copyright 2026 Anthropic PBC, licensed under Apache-2.0. The only edit: Bazel labels `//bazel:` and `//library/` are
rewritten to `@rattle//…` so that each host builds as its own module. Planted defects live in ../patches/ as diffs.

`set_tree/src/lib.rt` is, in rattle's tree, a link to `third_party/verus/tests/programs/set/tree/src/lib.rt`, which carries
the Verus project's license; it is reproduced in `set_tree/LICENSE.verus`.
