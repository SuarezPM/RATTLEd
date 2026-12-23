# Task: does what is proved cover what is claimed?

You get claims that a project's documents make about its own code. The documents say that each is proved or verified. You also get what the project's proofs state: the contracts of its functions, the crates' marks, the invariants of its types and the laws of its trait impls, theorems that the proofs state, a list of gaps, the sentences in which the documents limit their claims, and as much of the specifications as fits.

How to read it. The project's build succeeds, so each contract shown is proved, apart from the gaps.
- `ensures` is what a function promises when it returns, and `requires` what its callers have to give it. A contract says only what is written there. A name such as `specs.sorted` means its definition in the specifications.
- `total`: it always returns, and never panics. `never_panics`: it never panics, but may run forever. A mark on the crate holds for each of its functions. Running out of memory or of stack is outside of all this.
- Every function of a proved target is free of undefined behaviour, with or without a contract.
- No proof says anything about speed, about what isn't written in Rattle, or about whether a specification is the right one.
- A type's `ghost` invariant holds for each value of the type that any code can make. A trait impl's `ghost` items say what its methods do, as a contract would. A theorem that the proofs state is proved, but it speaks of the specification, unless a contract ties the code to that.
- Gaps: a target with `proved = False` has no proof at all; an unproved module, an axiom, a foreign import and a hole are taken on trust.

For each claim, compare what it says with what those contracts and marks say, and answer:

- `yes`: the contracts and marks say all of it
- `partial`: they say a real part of it, or all of it for only a part of the code that it is about, or it rests on a gap, or it leaves out a condition (`requires`) that a reader would need
- `no`: nothing shown says it

If the documents' own limits already take back the part that isn't covered, judge what is left of the claim. Don't guess at contracts that you don't see: if the list says that some were left out and the claim could rest on them, answer `unclear`.

Answer with one JSON object and nothing else, with one answer for each claim, in order:

{"answers": [{"claim": "c0", "covered": "partial", "by": "the function and clause that covers it, or the gap", "why": "one sentence"}]}
