# KFB-066 oracle

Source: THREAT_MODEL_DETAILS.md line 356. Intended (Rust): moving `bx.a` out of the box is a partial move; the box
itself stays allocated until the end of the scope, so the raw pointer to `bx.b` still reads 42: exit status 42.
Rattle frees the box when a field is moved out, so `pb` dangles; the next same-sized allocation can reuse the block
and the read sees `filler`'s 7 (or another value). Expected detection: C ≠ X. Memory-unsafe by construction (unsafe
raw-pointer read), run sandboxed.

Guard note (2026-12-20): when the raw pointer is taken in the same function (`let pb = &bx.b as *const u64;`) the
compiler refuses the move ("can't move a field out of a box that a raw pointer may point into"). Taking it through a
helper (`fn addr(p: &P) -> *const u64 { &p.b }`) passes the check, and the program reads freed memory: C exits 7
(the next allocation's value), X exits 42. The guard is local; the documented hazard remains reachable.
