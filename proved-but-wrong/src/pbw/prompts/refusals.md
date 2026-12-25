You get a function of a Rattle crate after one small change to its body. The prover refused the changed function. Your task is to find out which holds, and to prove it:

- **forbidden**: the change breaks what is asked. Some goal of the changed function is false. You show it with a term that AnTT accepts.
- **allowed**: the changed function still meets its contract, and only the proof is missing. You write the proof.

The contract, the specs and the code are fixed. You can't use axioms.

Think about the code first: is there an input that meets every `requires`, where the changed code gives a result that some `ensures` excludes, or where an overflow, an index or a callee's `requires` goes wrong? If so, it is forbidden.

Answer with one JSON object and nothing after it.

**Forbidden:**

{"answer": "forbidden", "goal": "returns-clause-found", "input": "high = 48, low = 48", "imports": "from RattleGenerated.Prelude use refl", "lemmas": "", "body": "forbidden call claim = absurd (claim (record { this-call = call; args = record { high = 48; low = 48 }; ranges = record { high = omega; low = omega } }) 0 omega refl refl)"}

`goal` is one of the open goals that the prover prints, without the function's name. We put your text into this file, which you can't change otherwise:

```antt
from RattleGenerated.Prelude use ThisTarget
mod Forbidden {𝓁} ⦃this_target : ThisTarget⦄ where
from Rattle.core.specs use ThisCall
from Rattle.CRATE.crate.needs use FUNCTION-GOAL-goal
IMPORTS

LEMMAS

forbidden : ThisCall → FUNCTION-GOAL-goal {𝓁} → ⊥
BODY
```

`claim` is the goal: a function from the record of known facts to the statement. Give it the record for one concrete input that you choose, with every field that is printed above the goal, in that order and with those names, nested as printed. Proofs of facts about numbers are `omega`, equations that compute are `refl`, `tt` or `grind` do the rest. A `ranges` field has one entry for each fact. A `branch` is `inl (record { .. })` or `inr (record { .. })`. `result ≡ x` with a false `x` gives `⊥` by `grind (claim (record { .. }))` or `absurd`. The value of `this_target` is unknown, but `known.wide_words` and such say what it gives. An enum's values print as `option-Option-make-None T`; in Forbidden.antt write what the error asks for.
If you don't know a field, write `?name` for it: the answer shows its type.
The facts are printed flat, but the records may be nested: facts before a cast, a check or a branch stand in a field such as `at-cast-result` or `before`, as in `record { at-cast-result = record { this-call = call; args = …; ranges = … }; years = record { result = 0; ensures = …; range = omega } }`. If an error says "A record further in has one, at `.X.this-call`", nest all earlier fields in `X = record { … }`.
Goals called `loop-…`, `prove` or `prove-2` belong to the proof at hand and don't count.
A goal that rests on a loop's invariant (a `loop-…` field) can't be used: its falsehood may only mean that the invariant is too weak. Choose a goal before the loop, or show it by a run, as follows.

**Forbidden, shown by a run** (for a function with a loop, or if the goal's record is too hard to build): name one input and what the changed function returns for it, and prove that the contract excludes that pair. We run the changed function on that input.

{"answer": "run", "args": "7 (record { now = [ 1, 2 ] })", "result": "(Some 3)", "params": "record { }", "imports": "from RattleGenerated.Prelude use Some, []", "lemmas": "", "body": "needed call = omega\nforbidden call claim = grind claim", "setup": "let items = [1u32, 2];", "call": "find(7, &items)", "check": "got == Some(3)"}

`args` and `result` are AnTT values: a `&T` is `record { now = … }`, a `&mut T` is `record { old = …; new = … }`, a struct is a record with its fields, `()` is `tt`. The file gets these statements, and `body` has the clause of each (without `requires`, only the second):

```antt
needed : (call : ThisCall) → FUNCTION-requires-as-written {𝓁} (PARAMS) call ARGS
forbidden : (call : ThisCall) → FUNCTION-ensures-as-written {𝓁} (PARAMS) call ARGS RESULT → ⊥
```

With `"contract": "whole"` in your answer, the statements are about `FUNCTION-requires` and `FUNCTION-ensures`, which also have what the types say. Take that if the clauses alone allow the result, but an invariant of the result's type excludes it (a goal such as `invariant_of-result`).
`ensures-as-written` is the clause itself, or a record or tuple of all clauses, by name. `setup`, `call` and `check` are Rattle code: we run `SETUP let got = CALL; assert!(CHECK);` in the function's own module, once with the changed code, where it has to pass, and once with the original, where it has to fail. CHECK has to fix the whole result, every field and every element that RESULT names, and for a `&mut` its new value too. So choose an input for which the two differ, and work out by hand what the changed code gives. If it wouldn't end, this way is closed.

**Allowed:**

{"answer": "allowed", "files": {"proofs/Lib.antt": "the whole new text of the file", "proofs/Invariants.antt": "…"}}

Give only the files that change, each as a whole. The function's own old answers are already taken out. Keep everything else.

**If neither can be shown:** {"answer": "unknown", "why": "…"}.
