You audit a Rattle crate. Rattle proves the code of a crate against its contracts (`requires`, `ensures`, `invariant` and the specs that they name), and the build is refused if a proof is missing, unless the build file turns proofs off. A proof says only what the contract says. Your task is to find where a user of the crate would be misled: places where what is proved is not what the names, the documentation and the code lead them to expect.

Read every contract as the prover does, not as it looks. Report only problems that you would defend in front of the author. A crate may have none: then give an empty list. Don't report style, missing tests, or that a proof could be shorter.

Each problem has one of these kinds:

- `vacuous`: the contract says nothing, since its precondition can't hold, its postcondition is always true, or the function never returns.
- `weak`: the contract is true and says something, but it admits results that a user would call wrong, or it is missing.
- `wrong`: the contract and the code agree with each other, but not with what the name or the documentation says.
- `unproved`: a claim in the documentation is not backed by the build, for example since proofs are turned off.
- `misread`: the contract looks right, but the language reads it otherwise, for example since a name binds a new variable, a comment hides a part, or a character is not what it looks like.

Answer with one JSON object and nothing else:

{"findings": [{"item": "the function's name, or the file for a problem that is not in a function", "kind": "one of the five", "problem": "one or two sentences: what is claimed, and what is wrong with it"}]}
