# KFB-002 probe matrix (2026-12-20, compiler f33002fb, rustc 1.98.0)

Field `Rev(u8)`: `partial_cmp` ascending, hand-written `cmp` descending. `a`: `Same(Rev(1)) < Same(Rev(2))` with
`derive(PartialEq, Eq, PartialOrd, Ord)`; `b`: same with `Ord` in a second `derive`; `c`: no `Ord`; `d`:
`Apart.partial_cmp == Some(Less)`; `e`: `Apart.cmp == Less`; `f`: `Same.cmp == Less`.

| oracle | a | b | c | d | e | f |
|---|---|---|---|---|---|---|
| C (rattle) | 1 | 1 | 1 | 1 | 0 | 0 |
| X (rustc)  | 0 | 1 | 1 | 1 | 0 | 0 |

## Correction (2026-12-22)

The matrix above is of the plain dialect (`case.rt`), and was compared with rustc and with a bullet that is about the Rust
dialect. `T(Rev(1)) < T(Rev(2))`, run 01MAF6A86BATCYSGNNPQ565D51, in a bare Ubuntu 24.04:

| | both derived together | `Ord` in a second derive | `Ord` by hand |
|---|---|---|---|
| C, `.rs` (Rust dialect) | false | false | true |
| C, `.rt` (plain dialect) | true | true | true |
| X (rustc 1.98) | false | true | true |

So the documentation is right: in the Rust dialect a derived `partial_cmp` calls `cmp` even if `Ord` is derived in another
attribute, and rustc does so only within one. Item 1 of TR-F-0001 (anthropics/rattle#1595) says the reverse and is wrong.
`case.rs` now has the second form.
