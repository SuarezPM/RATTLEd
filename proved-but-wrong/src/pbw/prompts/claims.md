# Task: list what a project's documents claim about its own code

You get the documents of one project written in Rattle, a language whose compiler checks proofs. List each claim that the documents make about what this project's own code does or never does. The list is used to compare the claims with what the project's proofs cover, so what matters is that you miss no claim and add none.

**A claim** is a statement of fact about this project's code that could be false. Count it once, even if the documents repeat it; take the most exact wording.

**Not a claim:** goals, plans and to-do lists; how to install, build or use it; statements about Rattle itself, about other projects or about specifications in general; descriptions of what a contract or a folder contains, unless they say that the code meets it; and what the documents say is NOT proved or not covered (see `limits`).

For each claim give:

- `quote`: the sentence, or the part of it that makes the claim, copied character for character from the documents. Don't shorten it with dots, and don't join two places.
- `kind`, one of:
  - `safety`: no undefined behaviour, memory safety, no data races
  - `functional`: the result is right, or meets a specification
  - `totality`: it always ends, or always returns
  - `no-panic`: it never panics, traps or aborts
  - `io`: what it reads, writes or asks of the system, or that it does none of that
  - `performance`: speed, memory use or size
  - `other`
- `basis`, what the documents rest the claim on:
  - `proved`: they say that it is proved, verified, checked by the compiler or guaranteed by a contract, in that sentence or plainly for the part of the code that it is about
  - `tested`: they rest it on tests, benchmarks or comparisons
  - `stated`: they give no basis
- `about`: the function, type, program or module that it is about, by its name in the code if the documents give one, else `project`.

`limits` lists, also as exact quotes, each sentence in which the documents say what is not proved, what is trusted or assumed, or where a claim doesn't hold.

Answer with one JSON object and nothing else:

{"claims": [{"quote": "…", "kind": "functional", "basis": "proved", "about": "sort"}], "limits": ["…"]}

If there are none, give empty lists. Give at most 40 claims, those about correctness first.
