# Translation validation: feasibility memo (TR-T033, 2026-12-22)

Question: can the MIR that the compiler makes of a program and the MIR that the reference makes be loaded in one AnTT check, and related there?

**Answer: yes, cheaply. But textual equality (Rung A) will hold for declarations and almost no function, so the work is in Rung B.**

Program: `tv/spike.rt`, 43 lines, 7 functions, 2 types; plain Rattle; no loop but one `while`, no IO. Both executables exit with 23.

## What worked

| Step | How | Cost |
|---|---|---|
| Compiler's MIR of the whole program | Rattle's `compiler/cli/listing`, step `mir` (`tv/mir.sh`) | 1 to 2 s |
| `listing` itself | `rattle build --unproved -O3` of its 79 crates (`tv/build_listing.py`), not stage 0 | 16 s, against about 2 h documented for stage 0 |
| MIR as AnTT terms | `listing terms`, then `bootstrap/recheck/quote.awk` unchanged | under 1 s |
| Reference's MIR as AnTT terms | stage 0 keeps it in `WORK/src/Mir*.antt` | 468 s for the program (names of the library reused); the library's 939 batches of MIR are most of it |
| Both in one check, with 4 equalities by `refl` | `tv/pair.py`, `TvPair.antt` | 0.3 s with a cache; 5.3 s and 323 MB with none (run 01MAFBJVCKBQCJ870DZQXBDC60) |
| Negative controls: two different types; `add` as it stands | `TvBad.antt` | both refused (run 01MAFBK0V9N8T1BGM3W5GXZXM1) |

Both sides are terms of one type, `RattleLanguage.Syntax.Function`, so no translation between two syntaxes is needed.

**Φ is a match by path.** The compiler's ids are hashes and the reference's are numbers, but both give each item's path. Our copy of `listing` has a step `names` (`tv/listing-names`), and `paths_of Every` gives the reference's. All 7 functions and both types match. Left over on the compiler's side: 3 promoted constants (`main::promoted-0…2`), the allocator's 4 functions and its `HEAP`, which have other places in the reference.

## What stands in the way of Rung A

1. **The compiler's MIR is already simplified.** It keeps a local in a variable; the reference stores each to memory and loads it again, in nested blocks. Statements: `add` 16 against 2, `sum` 80 against 13, `main` 127 against 22. No function of the 7 is the same up to names. We found no option that gives the MIR before this.
2. The reference's table of terms (`generics.terms`) holds entries that nothing names, so types are equal only without it.
3. The compiler inlines small library calls, so a library function's MIR takes part in its callers.

Consequence for the plan: Rung A stays for types, impls and signatures. For functions, use a normal form on the reference's side (promote each `with_storage` slot whose address isn't kept to a variable, drop blocks that nothing leaves, propagate copies) that is **proved** to keep the denotation; then compare. One such proof serves every function, and it is the natural shape of Rung B. A relation for each function, as in plan.md P6, is the fallback for loops.

## What is trusted, besides AnTT

- `quote.awk` and `listing terms`, for the compiler's side: they only move text, but nothing checks here that they keep the MIR. `bootstrap/recheck` closes that gap for a proved program by comparing with the verdict's statement.
- The reference's side is the module that stage 0 itself loads, looked up by id inside AnTT.
- The ids in `TvPair.antt` were written by the script; a wrong pair would give a refused or an empty claim, not a false one.

## Not tried

- Any statement about meaning (`RattleDenotation`): only syntax has been compared so far.
- `antt-core` on these files.
- A program in the Rust dialect: `listing mir` takes one (28 643 items), but its pair has not been made.
- Reusing the library's MIR between programs. Its items keep their ids if the crates before them are the same, so it should save most of the 468 s.

## Recommendation

Go on with TR-T034 and TR-T035, with Rung A for declarations, and put the effort in the proved normal form (TR-T036). First step there: state, for `add`, that both bodies have the same denotation, and prove it by hand. If that needs more than a few days, take the pivot of G5.

## Rung B, first steps (TR-T036, 2026-12-22)

**The denotations of the two sides are not equal, even for `add`.** A function's tree has a node for each access to memory (`with_storage`, `store`, `load`), since the machine interleaves them. The reference keeps every local in memory, so its trees have nodes that the compiler's lack. That the two agree for every caller is a statement about the machine (memory that no one else can reach may be left out), not about one function. So Rung B has two parts:

1. **`promote`** (`tv/lib_Promote.antt`), a function on syntax inside AnTT. It turns each slot that only whole loads and stores, or loads of one field, name into a variable, and `without_terms` drops the table of terms (the reference leaves unused entries, and a function with any entry reserves room for witness tables, so it has one more way to abort). Both run on `add`, `larger` and `swap`, and leave straight code close to the compiler's.
2. For each function, `denotation (without_terms (promote f)) ≡ denotation g`, for all arguments and declarations. This is what gets proved.

**What part 2 doesn't say.** That `promote` keeps a function's meaning on the machine is not proved here, and is the hard theorem. Until it is, a result of Rung B reads "equal up to promotion of private memory", and the paper has to say so. A fault in `promote` that hides a miscompilation is the risk; the controls are the reduced divergences.

**Result (run 01MAFPJQ3RTN8QCAHQ3FFSWD0H, `tv/rung_b.sh`, nothing from the cache, 21 s).** Three functions are proved for all `a b < 2^32`, for any other types, impls and thread locals of the program:

| Function | Reference | Compiler | Value |
|---|---|---|---|
| `larger` | 31677 | item7 | `cond (ltb a b) b a` |
| `u32::wrapping_add` | 14187 | item4 | `(a + b) % 2^32` |
| `u32::wrapping_mul` | 14189 | item9 | `(a * b) % 2^32` |

Method: `lib_Outcome.antt` has a pure evaluator for bodies without calls, loops, choices and memory, and one lemma by induction (`function_run`): if the evaluator gives a value, the denotation is the frame's reservation followed by that value. Each function then needs two equations between options, closed by `simp` with the range of each argument, and a split on each test.

Limits of the claim:
- Up to `promote` on the reference's side, as above. For the two wrapping functions `without_terms` is applied to the compiler's side too: both carry an unused table of terms.
- The target is x86_64, and the arguments are well-typed `u32`.
- Which function pairs with which comes from Φ (`match.py`), untrusted: a wrong pair makes a false statement, which is refused.

Controls: four changed functions. Branches exchanged (the proof is refused in each branch, with `a` against `b`), subtraction for addition, and `a + a` for `a + b`. Each is also evaluated at 3 and 5, so the refusal isn't a weakness of the tactic alone: the value is wrong (3 for 5, 4294967294 for 8, 6 for 8). An unchanged copy of `larger` written the same way equals item7 by `refl`. These are planted faults, not reduced divergences: the campaign has found none.

**A mistake of ours, kept as a lesson.** The first attempts compared the reference's `larger` with item3, which is `add`. The proof failed, rightly, and we first looked for the fault in the evaluator. Take each pair from Φ's output, never by hand.

**Next (T037).** `add`, `sum`, `area` and most real functions call others, and `sum` loops. For calls: the evaluator has to return a list of steps (a call, then what follows for each answer) and ids have to be renamed by Φ. For ≥ 20 functions (G5) the statements must be generated, not written.

## Rung B on the library (TR-T037, 2026-12-22)

**738 functions of Rattle's own library are proved equal on both sides, with statements and proofs made by a script (`tv/rung_b.py`).** 183 take arguments and 555 are constants, which are functions without arguments in MIR. Report the two apart: a constant is a weak test.

Population. Both sides hold the MIR of the whole library, not just of what one program reaches, so no more stage 0 runs were needed.

| Step | Functions |
|---|---|
| The compiler's functions, library and the program `spike.rt` | 18 377 |
| of these with no call, loop, or access to memory | 2 918 |
| of these with a partner by Φ | 1 547 |
| stated and tried | 738 |
| proved | **738** (183 with arguments, 555 constants) |
| not tried: a type that isn't an integer, `bool` or float (or generic) | 364 |
| not tried: the reference's body has `unreachable` 178, a call 148, an address 115, an intrinsic 4 | 445 |

Of the 2 918, 1 371 have no partner, most of them drop glue that only one side makes. All rows are in `tv/results.first.jsonl`.

The claim for one function: for all arguments of its types, on x86_64 and with any other declarations, `result_of` is one option on both sides (`same`); by `same_where` the denotations are then equal wherever that option is defined. Where it is undefined, as when `unchecked_mul` overflows, nothing is claimed about the denotations. Each function also has a witness (`defined`): arguments for which there is a value, so that no claim is "undefined equals undefined". Up to `promote` on the reference's side and `without_terms` on both, as before.

Size of the 183: 174 different bodies on the compiler's side; 2 to 27 statements (median 2) against 6 to 55 (median 14) in the reference; 41 have a branch, at most 4. None has the same text on both sides, so Rung A proves none of them. Most are one operation behind a call that was inlined, so this is evidence about operators, casts, constants and small branches, not about large functions.

Cost: median 7.5 s and 131 MiB for a function with arguments, including the proof scripts that failed first (three are tried in turn).

Checks:
- Again from an empty cache, all accepted, and then by `antt-core`, which has another kernel: `tv/fresh.functions.json` (run 01MAFQ98R8BFFM099CPMCQ5ADC) and `tv/fresh.constants.json` (run 01MAFQGH7R2D1AZ56H42N3W2MJ), no axiom.
- Controls: 60 functions drawn, 31 of which have another one with the same signature and another body. Each of the 31 stated against that one was refused, and each by the statement `same` alone (`tv/results.controls.jsonl`, run 01MAFPWKRHXBZDAWX69QAQD0Y2). A refusal says that no proof was found; it doesn't prove the two differ.
- A lookup that fails gives a body that nothing equals.

Threats: `quote.awk` and `listing terms` move the compiler's text unchecked; `promote` isn't proved on the machine; both sides may share a fault in the library's source, which this can't see.

**Deviation from TR-SC-006.** It asks for functions of 10 programs. These are of the library, which every program has, and of one program. Programs' own functions nearly all call something, so they wait for calls in `outcome`.

**Second pass: `unreachable` in the reference's body (runs 01MAFQPDQJAGE6SMZNF49X2HCM, 01MAFQT22FVZHXJG4BJPHEAB1H).** 34 more functions could be stated, and 16 of them are proved, so the total is **754 of 772 tried: 199 with arguments and 555 constants**. `is_whitespace` needed a larger budget. The 18 left are not divergences as far as we know, but nothing is proved about them either. For the four looked at:
- `abs_diff` and `device` build a tuple. Its type is an entry of the table that `without_terms` drops, so both sides are undefined for the evaluator. There `same` was proved for `abs_diff`, and only the witness `defined` refused it: without that check we would have counted an empty claim.
- `steps_between` and `excess` leave early past a value of type `unit`, and the reference's side is undefined for the evaluator. Cause not found yet.

**Third pass: structs, tuples, enums, floats and pointers (`--typed`, `tv/concrete.py`, `tv/lib_Rename.antt`).** Totals now, of 1 547 paired functions: **963 proved (360 with arguments, 603 constants)**, 15 tried without a proof, 569 not stated. These replace the totals above.

Of the 360 with arguments, 79 have a branch, 54 are drop glue (mostly empty) and 62 have at most one statement; there are 282 different bodies. The paper should give these numbers beside the total.

What changed:
- The table of terms stays on both sides if the compiler's function has one. `gives_where` (lib_Outcome) then asks that both have a table or neither has. `without_terms` is used only where the compiler has no table.
- The reference's ids of types are replaced by the compiler's by Φ (`renamed`). Arguments are written with every variant and field, and there is a statement for each form.
- Both functions are read with the compiler's definitions of types. So a function counts only if the reference defines each of its types alike (`shape`: parameters, fields, `repr`). **This check came after the first run, and took away 53 functions that had been proved without it.**
- The reference's own id for `!` is declared; `promote` also takes `size_from`, `align_from` and `is_same`.

How the two sides' types differ (of 696 pairs that could be compared, 310 are alike): the reference often passes a field's type as a parameter where the compiler writes the type, `PhantomData` has no parameter in the reference, and the compiler fixes orders of fields and, for `cmp::Ordering`, the numbers of the variants. The last two are choices of layout, which the language leaves open, so they are no divergence.

Controls: 40 functions stated against another one with the same types and another body, all 40 refused (run 01MAFS3EZ8M1VCX8TBACVCQR2P). With the 31 before: 71 of 71.

Not stated: generic functions 223, calls or addresses in the reference's body about 270, and those with types defined otherwise 53.

Runs: 01MAFRZYPBMSZW9NGSXNHQ35WC (typed), 01MAFSFVBFEEMM93CVNNF7CR36 (after the fixes); rechecked from an empty cache and with antt-core, 01MAFSQ7VZWEVCN2RWBQVSC0N7 and the run of `tr-tv-fresh-typed.log`.

**Calls: `tv/lib_Story.antt` (AnTT, 35 declarations and the helpers, no hole).** A `Story` is a finite tree that computes: a value, undefined behaviour, or an operation with what follows each answer. It opens every statement but loops, vectors, bulk operations, `read_constant`, `with_witness` and intrinsics, which it keeps as they are. `function_told` has no condition: the story of any function gives its denotation. So, unlike `gives`, it also compares undefined behaviour, memory and calls. The callees' ids are renamed by Φ (`calling`), and a call's answer is any value.

`add` of `spike.rt`, which calls `wrapping_add`, is proved with it for all well-typed arguments. A trial of 24 library functions that call others (`rung_b.py --story`) had 5 proved of 20 finished: `core::num::signed::ones::impl-isize::isolate_lowest_one`, `core::num::elementary::narrow::tanh_by_f64`, `core::num::signed::powers::impl-isize::strict_pow`, `core::num::unsigned::powers::impl-usize::isqrt`, `core::num::unsigned::dividing::impl-usize::wrapping_div`. The others stop at a tactic's limit of 32 million steps, since `simp` unfolds what follows a call before it rewrites the range tests.

Next: a story that leaves out the type tests on copies between variables of one type, with a lemma that they always pass if the locals are well typed. Then the ranges are needed once, at the start.

**The story with branches (same day).** The first `Story` stopped at each test about a variable, and what followed was carried along unevaluated, so a tactic met its limit. Now a test is a node (`branch`), an option is opened as "a test and what it holds", and operators and casts are taken step by step. A story then computes to its end for unknown arguments, and `told` turns it into the denotation (`function_told`, 55 declarations, no hole, no condition). The proof of a pair is an equation between the told trees.

**Types that were tested once (`tv/lib_Known.antt`, 53 declarations, no hole).** The reference copies each value several times, and the semantics tests its type at each write, so the two trees differed by repeated tests. In `known_story` the locals come with the type that each value was tested for, and a copy between variables of one type has no test. The lemma `known_told` has no condition: the tree told is the denotation. Its proof carries the invariant that every tag is true (`Sound`) through each statement and whatever follows it (`Related`), and forgets all tags at what isn't opened.

With it, most pairs are equal by computation: the proof is `refl`. The statement is also stronger than before. The arguments are any values, well typed or not; undefined behaviour is compared; so are calls, with any answer. What stays the same: up to `promote` on the reference's side, the ids by Φ, and the compiler's definitions of types, which have to say what the reference's do.

A control of this pass was accepted: `i64::is_negative` against `isize::is_negative`. On x86_64 they are one function, so the statement is true. Wrong pairs are now drawn with `usize` read as `u64` and `isize` as `i64`.

## Rung B on programs (TR-T037, 2026-12-23)

`ten.py` takes the 16 smallest programs. `compiler_side.sh` had written all ids on one line, where the listing wants a line for each crate; fixed. 45 of 195 functions are proved by computation, one more with a longer story (`case0::f`), and the first method adds none. All 46 are rechecked; 24 of 24 wrong pairs are refused. Results and what they mean: `tv/DECISION.md`.
