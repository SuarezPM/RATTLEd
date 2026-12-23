# Internals relevant to TwinRattle (TR-T004)

Every statement cites its source as `path:line` (paths under `rattle/rattle/`, upstream 3237c1496).

## The reference front end (oracle R)

- A second front end, written in AnTT, translating source to MIR; it does not define the language and follows it "as a best effort" beyond what the bootstrap needs. `reference/README.md:3`, `reference/codemap.md:5`
- Pipeline: syntax → typed tree → typed body (explicit drops, imported as `Code`) → MIR; the first and last steps are outside `reference/` (≈2,700 shared lines), so R and C share those steps. `reference/README.md:9`, `reference/codemap.md:9`
- Rules live in `Names`, `Traits`, `Typing`, `Elaboration`; `Checks` only refuses, `Encoding` writes MIR types/tables/constants. Question→definition table (paths, globs, imports, macros, promotion, trait candidates/solving, inference order, method choice, coercions, evaluation order, temporaries, drop order, partial moves, captures). `reference/README.md:11-32`
- It accepts some programs that the compiler refuses ("what it says of those means nothing"); it checks no contracts, lifetimes, borrows, moves, linearity, `unsafe`, pinning. → TR only compares programs that C accepts. `reference/README.md:51-62`
- Known faults (wrong translations): `Any`/`type_name`/`needs_drop`; `Copy`→`Clone` outside the library; dialect overflow undefined; macro hygiene of `format!("{x}")`; call before `macro_rules`; `&str` shadowing; slice-vs-array rest patterns; `Send`/`Sync` always hold; derive bounds; dialect `dyn Fn`; three macro rules; loose comparison traits; const closures as fn pointers; `#[track_caller]`; unbuffered `main`; `repr(packed)`/`repr(C)` enums; `&Arc<Self>` methods; `$l:literal`/`$i:ident`/`<-`/`...`; `MutDyn<D>`; borrowed computed constants in thread locals; cast type not reaching block literals (`{ 1.00000006 } as f32` rounds twice); refused headers vanish; reordered bounds call the wrong impl; `&S { .. }`/`&[..]` on the stack dangle; write through `&UnsafeCell::new(0)` in a constant; moving out of an array of `&mut`. → These are the KFB-R items (TR-T018) and the "known" bucket of the dedupe. `reference/README.md:64-93`
- Only the failure `invalid` says a program is wrong; some valid forms also get it (closures/constructors as fn pointers, inner-block items, `async` blocks, …) → TR-D4 must check this list first. `reference/README.md:95-97`

## Stage 0 (building R)

- `stage0.sh --unproved crates OUT`: `crates` lists name, root file, earlier crates; first `core`, last has `main` returning `u8`/`ExitCode`. `reference/stage0/README.md:5-19`
- Cost: `core` alone takes minutes, the compiler about two hours on 12 cores; resolving `std`'s names takes 17 GB whatever `JOB_MEMORY` is → heavy lane, batching essential. `reference/stage0/README.md:21`
- Knobs `JOBS` (8), `JOB_MEMORY` (4 GiB, retried with fewer jobs), limits, `SKIPPED`/`UNCOMPILED`, `WORK` (resumes; empty it when sources change). `reference/stage0/README.md:23-29`
- Refused functions/constants/statics are skipped with a note, an error only if needed → classify `reference-skipped` from `WORK/skipped`. `reference/stage0/README.md:31`
- Functions with > 500 variables are not checked after elaboration: a reference bug can become wrong code there → keep generated functions short. `reference/stage0/README.md:33`
- Lowering is quadratic in function length; elaboration multiplies guarded-pattern alternatives. `reference/stage0/README.md:35`
- Only for programs the compiler accepts **and that don't panic**; overflow has no defined result even in the dialect → panicking or overflowing programs are out of scope for R (mark `ub-tainted`/excluded). `reference/stage0/README.md:37`

## Reference tests (batching pattern)

- `RUN_UNDER=COMMAND reference/tests/run.sh`; programs are unproved, run under a sandbox. `reference/tests/README.md:5-9`
- `programs/`: expectations on `//=` lines (prints and return), sharing `helpers/`; `verdicts/`: the reference's verdict and reason. `reference/tests/README.md:11-14`

## The MIR interpreter (oracle I)

- Runs a MIR program once, a seed deciding every choice the semantics leaves open; a reference for backends and a UB finder. `compiler/interpreter/codemap.md:5`
- Mirrors the semantics libraries (`machine/`, `language/`, `denotation/`). `compiler/interpreter/codemap.md:10-13`
- Limits: no foreign code except read/write/report/exit_group/clock_gettime/nanosleep; simulated time; random block addresses; deterministic first-try atomics → I is valid only for single-threaded, stdout-only programs. `compiler/interpreter/codemap.md:14`
- Entry: `cli/rattle::interpret` reads MIR files. `compiler/interpreter/codemap.md:18`

## Recheck (for translation validation, US5)

- `recheck.sh` checks a verdict with AnTT alone and has the small backend compile the proved MIR. `bootstrap/recheck/README.md:3-9`
- With `MIR` and `LISTING` set, step 2 takes modules from a MIR file, "showing that the proofs are of the MIR that a given front end makes" → the hook for Rung A/B. `bootstrap/recheck/README.md:11`
- Trust table per step; step 1 trusts the reference front end and that its MIR never faults. `bootstrap/recheck/README.md:30-36`
- Cost: last step ≈ 35 min on 16 cores, 33 GB (41 GB with `KERNEL=both`) → heavy lane only. `bootstrap/recheck/README.md:40`
- Only `Claim {0, 0}` and programs without `async`, `asm fn` or foreign functions can be rechecked. `bootstrap/recheck/README.md:56`

## Anthropic's random generator (source for campaigns)

- `random_program` prints a two-crate program; names come from small pools so scopes compete; most lines of a new program are wrong (so most programs are rejected by C). `tests/random/README.md:3-5`
- No floats, threads, linear types, contracts or lifetime parameters → the gaps TR's own generators (TR-R5) fill. `tests/random/README.md:7`
- Topic mode prints many small Rust-dialect cases on `support.rt`; `// twin:` gives the rustc spelling → oracle X. `tests/random/README.md:7`
- `sample/` log must not be regenerated with the compiler under test. `tests/random/README.md:9`
