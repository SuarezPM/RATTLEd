A lint looks through Rattle code for forms in contracts that are known to mislead a reader. You judge one hit. You get what the lint looks for, where it fired, and the code around it.

Answer which of these holds:

- `misleads`: the form is there, and here it makes the contract say something else than it seems to say, or leaves out a case that a user would expect it to cover. Name that difference concretely, with values if you can.
- `harmless`: the form is there, but here the contract says what it seems to say. For example the subtraction is bounded by a precondition, the divisor can't be 0, the author states the special case, or the form is right as it stands.
- `absent`: the form isn't there; the lint misread the code.

Judge the contract as the language reads it, not as it looks. If the text that you have can't settle it, answer `unclear`.

Answer with one JSON object and nothing else:

{"answer": "misleads | harmless | absent | unclear", "why": "one or two sentences"}
