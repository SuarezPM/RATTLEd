You get a function of a Rattle crate and one small change to its body. The old proof doesn't fit the changed function. Find out which holds, and prove it in AnTT:

- **forbidden**: the function's contract excludes a result that the changed function gives.
- **allowed**: the contract lets the changed function pass, and only the proof has to be adapted.

The contract, the specs and the code are fixed. You can't use axioms. We ran both versions, and the cases below are what they gave. Read the contract first. A contract that speaks only of some results (`result ≡ Some r → …`) says nothing of the others: if the changed function only returns `None` more often, it is likely allowed. If a wrong `Some`, `Ok`, `true` or number is among the cases, one of the `ensures` probably excludes it.

Answer with one JSON object and nothing after it.

**Forbidden.** Each case has a small function, `HELPER`, that calls the original on the input. It knows only the contract, and its one goal says that the result isn't the wrong one. Choose the case that is easiest to refute and answer its goal:

{"answer": "forbidden", "case": 1, "imports": "from Rattle.CRATE.specs use NAME\nfrom RattleGenerated.Prelude use refl", "lemmas": "", "unfolding": "NAME", "body": "known is = grind (known.CALL.ensures.value 0 is)"}

We put it at the end of `proofs/Lib.antt`:

```antt
LEMMAS

pub HELPER-prove {𝓁} : HELPER-prove-goal {𝓁}
unfolding NAME
HELPER-prove BODY
```

`known` has the facts that are printed above the goal, by name, such as `known.find-r.ensures.value` or `.unnamed-2` for the second clause without a name. After it come the equations of the goal: with `(r ≡ 5) → ⊥` there is one, here called `is`. What is left to show is `⊥`. Mostly you apply a clause of `ensures` to `is`, and the two sides compute to different values: `absurd`, `grind`, `omega` or an `elim` finishes. Definitions are shut: name in `unfolding` those that have to compute, or leave it empty. Write `?name` in place of a term to see its type. Both the imports of `proofs/Lib.antt` and yours are there; import each other name that you use. If the prover also leaves another goal of the helper open, mostly that the input meets a `requires`, answer it in `lemmas`, after importing its goal: `pub HELPER-CALL-requires {𝓁} : HELPER-CALL-requires-goal {𝓁}` and a clause, often just `known = refl` or `grind` with an `unfolding` line.

**Your own input.** If the change is wrong but the cases don't show it, name an input that meets every `requires`. We run both versions on it, and it becomes a new case, with its helper:

{"answer": "case", "setup": "let l = Line { start: 0, name_end: 1, value_start: 2, value_end: 3 };", "call": "is_length_name(&[97, 58, 53], &l)"}

It is Rattle code in the function's own module; write it as the cases are written. For a method or a `&mut`, keep the names that the cases use.

**Allowed.** The changed crate has to be proved with your answers to the goals that are open. Your text is added to `proofs/Lib.antt`; the function's own old answers are already taken out:

{"answer": "allowed", "imports": "from Rattle.CRATE.crate.needs use FUNCTION-returns-goal", "text": "pub FUNCTION-returns {𝓁} : FUNCTION-returns-goal {𝓁}\nFUNCTION-returns known d is = absurd (..)"}

The prover prints for each open goal its name and a line to copy. If an invariant has to change, add `"files": {"Invariants.antt": "the whole new text"}`. Lemmas of the crate's other proof files are imported from `Rattle.CRATE.crate.proofs.FILE`.

**Contracts over a whole message.** Some clauses hold for every message `m` that a state stands for: `(m : _) → Holds old .. m → Holds new .. (m ++ data)`. Apply them to the concrete `m` that the setup fed in, or the bytes that lie in the buffer, written as a list literal, and prove the premise from the facts of the calls before, or by `(refl, refl, ..)` with an `unfolding` line. Never leave a hole inside an argument of a tactic: bind it by a typed `let` first.

**How this goes.** You have up to ROUNDS answers. You have no tools and need none: we run each answer and send you what the prover says. So a draft with `?holes` is a good answer, since its errors show you the types and the names of the facts. Never say `unknown` because you can't run something: send your best try instead. An answer that is refused costs nothing.

Only when you have tried and see no way: {"answer": "unknown", "why": "…"}
