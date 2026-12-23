# G5: what the translation-validation part claims (TR-T038, TR-T039, 2026-12-23)

**Decision.** The part stays in the paper, as equalities of single functions. It claims no validated program. Gate G5 asks for 20 non-trivial functions or a pivot; there are 346 (`tv/results.jsonl`), so there is no pivot.

| | functions stated for | proved | with arguments | non-trivial | failed | outside |
|---|---|---|---|---|---|---|
| Library (core to std) | 9 430 | 1 324 | 701 | 338 | 331 | 7 775 |
| 16 programs of the reference's tests | 195 | 46 | 30 | 8 | 15 | 134 |

Non-trivial: it has arguments, and a test, a call or three assignments. Every proof was accepted again from an empty cache and by `antt-core` (library 01MAGACZV5WXCVWZEBS8N7K5CY and 01MAGASSDY4WSV3HRP5FPWCQH9, programs 01MAGPEW3GCV72RPD1AT42MN4K). Wrong pairs: library 1 083 of 1 085 refused, and the two accepted are true statements; programs 24 of 24 refused (01MAGPD7WA7VREMEK3BX7EX9KV). Time and peak memory are in each row; steps are not, since the checker prints none for an accepted declaration.

The 16 programs are the smallest of the reference's tests with two functions or more that C, R and I agree on. They were not chosen by how they prove.

## The smallest fully proved program

`macros/promoted_block.rt` (`fn f() -> &'static u8 { &{ 5 } } pub fn main() -> u8 { *f() }`): its `main` reaches two functions, and both are proved and rechecked. It isn't validated as a program. A transfer of `IsVerified … crates main claim` between the two sides' `crates`, in the shape of `bootstrap/recheck/Result.antt`, lacks three lemmas:

1. **Promotion has no theorem on the machine.** The reference keeps each local in memory (`with_storage`), so `f` allocates three slots there and none in the compiler's MIR. We prove the function equal *after* `promote`, which is a function on syntax. That `promote` keeps what a caller can see is a claim about memory: that a fresh slot whose address is only used by loads and stores of the whole slot can be a variable. The denotation is a tree that shows each access, so the claim is false of trees, and has to be proved of runs. Both functions of this program need it.
2. **Ids differ.** `IsVerified` takes the whole table of crates. The equalities are up to Φ (the ids of functions, types and statics), so a lemma is needed that a program's runs don't change if its ids are renamed one to one. Φ is not one to one on all items: of the batch's items, some exist on one side only.
3. **The table holds the library too.** `crates` names every item, reached or not, and 7 775 of the library's pairs are outside the method. So a lemma is needed that items that `main` doesn't reach don't matter. For most programs the reached part isn't proved either: `operators/update_box.rt` reaches 307 functions, of which 34 are proved.

Lemma 1 is a simulation proof over the machine's memory; 2 and 3 are inductions over the denotation. None was started. So TR-SC-006's first half is met (195 functions in 16 programs, 9 430 of the library), and its second half is replaced by these reasons.

## What keeps functions outside

Of the library's 7 775: 3 142 have other callees in the reference's body, so one side has inlined some; 1 844 are generic; 1 289 call through a table or a pointer; 853 have a type that the reference defines in another way. The rest are forms that aren't opened. These are limits of the method, and no sign of a wrong translation.
