# What a refusal shows: plan, fixed on 2026-12-25 before any result

**Question.** The prover refused 3,893 of 4,843 small changes. Did it refuse because the contract forbids the changed program, or because the proof at hand no longer goes through?

**Why it matters.** The paper counts refusals. RATTLEd's README concludes from them that "most contracts of public projects are tight". The count stands. The conclusion needs this answer.

**Sample.** 300 of the 3,893, drawn at random without replacement, seed 20261225 (`data/refusals.sample.json`).

**Fixed.** Contracts, specs, the contracts of callees and Rattle stay as they are. Only the changed function's body differs from the project. No axiom, no `proved = False`.

**Three answers, each needs its evidence:**

| Answer | Evidence |
|---|---|
| allowed | the changed function passes with other files in `proofs/`, and a fresh build of the crate confirms it |
| forbidden | (a) AnTT accepts a term of type `GOAL → ⊥` for a goal of the changed function that rests on no loop invariant; or (b) for an input that meets every `requires`, the changed function runs to a result (or to a fault that the language excludes) and AnTT accepts that the contract is false of that input and result |
| open | neither |

A forbidden change is marked **contract** if the false goal is an `ensures`, and **language** if it is one that every Rattle program has (overflow, index, `requires` of a callee).
"Open" is never counted with either.

**Steps.** 1) By machine, for all 300: run the change again (it has to be refused again); take away the function's own hand-written answers; let the project's tactic try; then give each open goal to a list of tactics. 2) For what stays open: certificates written by agents and checked by the same harness; if all 300 are too many, in the sample's random order, and the rest stays open.

**Controls.** A pair of functions with one hand proof and one change, where one contract allows the change and the other forbids it: the harness has to tell them apart, and has to refuse the two certificates when they are exchanged.

**Report.** The three shares with 95 % intervals (Wilson), by contract and language, and by whether the function had hand-written proofs. Before step 1, from the saved logs: 2,500 of the 3,893 refused changes are in functions without hand-written answers or invariants, 404 have an invariant only, and 989 have answers.

**What would change the texts.** If the allowed share is above 10 %, or the forbidden share can't be shown to be above half, "tight" goes from the README, and version 2 of the paper says so in the abstract.

## Changes to the plan

- 2026-12-25, after the first seven certificates and before any count: a false goal also has to be one that is *asked* of the function. A loop's invariant or measure and a `prove!` in the body are steps of the author's own proof. Two of the seven rested on such a goal and were thrown away.
- 2026-12-25, after step 1: **an error in the paper's data.** A change that doesn't compile was counted as refused by the prover. The saved logs show 72 of these, and 11 more for which our tool named a function that `.dev` doesn't know, so nothing was asked. That is 83 of the 3,893. (One project's log, 35 changes, is gone; its changes will be asked again.) Without them the prover refused 3,810 of 4,760, 80.0 % and not 80.4 %. 11 of the 83 are in this sample. They are neither allowed, forbidden nor open: they leave the sample, which has 289 refusals then.
- Same day, after reading the first runs: the check of a run has to fix the whole result, since AnTT's claim is about the whole. The prompt says so now. Certificates whose check fixes only a part are made again.
- 2026-12-25, 17:25: the certificates were written by Muse Ember 1.1 (OpenCode) until its usage limit. By the owner's decision the rest is written by Claude Sonnet 5.6 at low effort, with the same prompt, documents and rounds. Cases in which Muse gave no answer because of the limit were taken out and are asked again. Who writes a certificate doesn't matter for its worth, since AnTT judges it; it may matter for how many stay open.
- Same day, 19:10: 26 cases were asked again (no answer because of a limit, a check that fixed a part only, or fewer than three tries).
- Same day, 19:31, on reading the kinds of goals before the final count: seven certificates broke the plan's own rule. One had the goal `blocks-init`, which is the invariant of a loop with a label (our filter knew only `loop-…`). Six took their state from the invariant of a loop with a label, and another invariant could exclude that state. They are thrown away and asked again, the filter knows labels now, and a test has both forms.
- Same day, 19:33, on reading the fifth "allowed" change: it lies in a `prove!`, which is a note to the prover, so the program is the same. 18 of the 4,760 changes are of that kind, all refused, in two projects. A change of the proof is no change of the program, so they count nowhere: 3,792 of 4,742 (80.0 %). One was in the sample, which has 288 refusals then. The generator skips them now, with a test.
