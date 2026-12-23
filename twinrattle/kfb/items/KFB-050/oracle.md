# KFB-050 oracle

Source: THREAT_MODEL_DETAILS.md (KFB-050 line in meta.json). Intended (Rust, rustc 1.98): the closure only reads its
capture, so it is `Fn`; at the call site its concrete type is known and the call borrows it, so the capture drops at
the end of the scope: stdout `call after drop1 call after drop2 `. Rattle takes it as `FnOnce` (the callee's bound),
so the call consumes it and drops the capture inside the call: `call drop1 after call drop2 after `.
Expected detection: C ≠ X (stdout).
