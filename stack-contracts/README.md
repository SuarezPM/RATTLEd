# Does the contract forbid it?

What the contracts of Rattle Foundation's libraries say of 1,450 planted bugs. Preview 4 (tag `v0.1.0-preview.4`, 9e578227), 16 crates of [`stack/`](https://github.com/rattle-foundation/rattle/tree/v0.1.0-preview.4/stack), 27 December 2026. The paper is [`paper/main.pdf`](paper/main.pdf), four pages, [doi:10.5281/zenodo.25697925](https://doi.org/10.5281/zenodo.25697925). Asked for in [rattle-foundation/rattle#408](https://github.com/rattle-foundation/rattle/issues/408).

A proof that breaks doesn't show that the contract forbids the change: perhaps only the old proof doesn't fit. So for each planted bug we looked for one of two things, a reason why no proof can exist, or a new proof.

**Of 1,450 planted bugs that the proof notices, the contract forbids 1,336 (92.1 %), it allows 30 (2.1 %), and 84 stay open (5.8 %).** 18 of the 30 made no difference that we could see. The other 12 are in `http/src/head.rt`, and what they show of its contracts is already written down in that crate's README.

## Counts

1,711 changes: 239 don't compile, 22 survive the crate's own proof, 1,450 are noticed.

| Crate | Noticed | Forbidden | Allowed | Doesn't end, by our reading | Open |
|---|---:|---:|---:|---:|---:|
| chacha20 | 98 | 98 | 0 | 0 | 0 |
| sha256 | 103 | 101 | 0 | 2 | 0 |
| hkdf | 32 | 32 | 0 | 0 | 0 |
| aead | 28 | 28 | 0 | 0 | 0 |
| hmac | 21 | 21 | 0 | 0 | 0 |
| pbkdf2 | 12 | 12 | 0 | 0 | 0 |
| http/chunked | 72 | 70 | 0 | 2 | 0 |
| poly1305 | 136 | 131 | 1 | 0 | 4 |
| sha512 | 122 | 117 | 1 | 0 | 4 |
| http (`head`) | 249 | 229 | 12 | 2 | 6 |
| aes | 241 | 216 | 1 | 15 | 9 |
| tls | 85 | 74 | 0 | 1 | 10 |
| gcm | 123 | 104 | 2 | 4 | 13 |
| http/framing | 36 | 30 | 0 | 5 | 1 |
| mont | 90 | 73 | 13 | 0 | 4 |
| aesgcm | 2 | 0 | 0 | 0 | 2 |
| **All** | **1,450** | **1,336** | **30** | **31** | **53** |

## What the 1,336 rest on

| Evidence | Changes |
|---|---:|
| `cargo rattle strength` proved that the contract allows one result for an input, and the changed function gave another | 611 |
| It panics on an input where the original doesn't, and its contract doesn't let it: a run, no proof | 320 |
| AnTT refutes the wrong result from the contract alone, by the default tactic | 262 |
| The same, with a proof written by Haiku 5.5 | 143 |

So 405 have a proof for the very result, 611 a proof for the function and a run, and 320 a run.

- For each of the 405, the same proof with the right result was refused.
- 353 of the changes count on inputs that have to meet a `requires`. The prover confirmed it for 323. For 15 (`http`, `line_ok`) we computed the condition, and for 15 (`Gcm`) it is a length limit of 2^36 - 32 bytes that inputs of 300 bytes meet.
- None of the 22 that survive the crate's own proof is among the forbidden.
- We read 30 of the forbidden, drawn at random: 30 right.
- 64 noticed changes are `forbidden` and 3 `allowed` for the script's own second look. We contradict none of the 67.

## The 30 allowed

Each was proved with adapted proofs, and then again from nothing. The contracts stayed as they are; two of the 30 needed another loop invariant.

- **No bug (15).** Operands of a sum, a product or a comparison swapped: 12 in `mont` `round`, 1 in `mont` `sub`, 1 in `gcm` `open_in_place`. And `aes` `schedule_temp`, `nk >= 6` for `nk > 6`, where `nk` is 4 or 8.
- **A bound that only changes the way (3).** `poly1305` `update`, `sha512` `State512::update` and `gcm` `apply_keystream`: `>` for `>=` or `<` for `<=`. No input of ours gave another result.
- **It never ends (9).** In `http` `head.rt`, the step of the loop is gone in `tchar_end`, `vchar_end`, `field_end`, `blank_end`, `name_end`, `address_end`, `digits_end`, `blank_start` and `number_from`. They are `#[never_panics]` and not `#[total]`. **The README says so**: "it does not prove that they end".
- **It refuses more (3).** `digit_at`, `coding_state` and `read` give up on what they should take. The contracts speak only of what is accepted. **The README says so too**: "a reader that refused every request would keep it".

So we found **no weak contract that the Foundation hasn't written down**, and nothing for an issue of its own. What these 12 show is what the two sentences cost: a reader that hangs on the first letter is proved.

## What is open

- **31 loops** whose step is gone, in functions that are `#[total]`. We read each: nothing else changes the condition, so it never ends, and `#[total]` forbids that. No tool showed it, so they count as open.
- **23** where no input gave a difference. Most look like changes that make none.
- **21** that our reading of the contract forbids, without a proof: 8 in `aes` `new`, 5 in `gcm`, 8 elsewhere.
- **9** with another result: 6 in `tls` (`Opener::open`, `open_one`), 2 in `http` `field_lines`, 1 in `http/framing` `header`. `Opener::open` is one of the two that Couplet found loose the same day (rattle-foundation/rattle#801): the contract doesn't say which error comes back.

## Limits

- One model (Haiku 5.5, low and medium) wrote the proofs behind 173 answers, but for a few that the default tactic found. It can't make a wrong one pass, but another might settle some of the open ones.
- `strength` and the helpers of the 405 rest on the same command of Preview 4 and on AnTT.
- Private functions were made `pub` in a copy, so that `strength` asks about them. Their contracts are unchanged.
- "It panics" is seen in a build without proofs, with the compiler's run-time checks.
- These are six kinds of small change without `panic`, not the bugs that people make.

## Files

| Path | What |
|---|---|
| [`OPEN.md`](OPEN.md) | the 84 open changes by name |
| `data/answers.jsonl.gz` | all 1,711 changes, one line each: the change, the answer, what it rests on, an input with both results, and the proof |
| `data/strength.jsonl.gz` | what `cargo rattle strength` said of each function |
| `scripts/recheck.py` | checks the 405 refutations and the 30 allowed changes again, and asks no model |
| `scripts/strength.py`, `runs.py`, `witness.py`, `needs.py` | the steps without a model |
| `scripts/inputs.py` | the inputs for each of the 184 functions |
| `scripts/ask4.py`, `ask4.prompt.md`, `serve4.py` | the questions to a model, and the prover's side of them |
| `scripts/proof_controls.py` | the Foundation's script at d2568d88 (Apache-2.0, Open Rattle contributors), unchanged |

## Checking the proofs again

It takes Linux, Python 3.11, about 12 GB of memory and some time. The code of others runs, so use a container without a network.

```sh
# the release and the sources of its tag
gh release download v0.1.0-preview.4 -R rattle-foundation/rattle -p rattle-x86_64-linux.tar.xz && tar xJf rattle-x86_64-linux.tar.xz
git clone --depth 1 -b v0.1.0-preview.4 https://github.com/rattle-foundation/rattle checkout
export P=$PWD/rattle-x86_64-linux K=$PWD/checkout W=$PWD/work S=$PWD/scripts
mkdir -p $W && cp $S/proof_controls.py $K/stack/ && cp $S/*.py $W/
python3 $W/strength.py $W/strength 4 crypto/mont      # lays the copies in $W/s, and asks about one crate
python3 $W/recheck.py data/answers.jsonl.gz $W/again.jsonl
```

It took us 15 minutes. The last line says `all again` or `NOT ALL`, and `again.jsonl` has a line for each.

Data: CC0 1.0. Code: Apache-2.0. The changes quote short pieces of the Foundation's code, which is Apache-2.0.
