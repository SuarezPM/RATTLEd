# TwinRattle

Tests and translation validation of the front end of [Rattle](https://github.com/anthropics/rattle), the step from source text to MIR that Rattle's own theorem doesn't cover. The paper is in [paper/main.pdf](paper/main.pdf):

> Pablo M. Suárez. *TwinRattle: Testing and Translation Validation of the Trusted Front End of a Verified Compiler.* Preprint, 2026. [doi:10.5281/zenodo.25584310](https://doi.org/10.5281/zenodo.25584310) <!-- [tier: trusted] -->

| We asked | We measured |
|---|---|
| Do four implementations agree? | on 57,120 generated programs, all but 77, for three known or documented causes, and 69 on which rustc crashed |
| What would such tests miss? | of 120 documented faults and gaps they show 77 |
| Do the two front ends' MIR mean the same? | proved for 1,370 of 9,625 pairs of functions <!-- [tier: PROVED] --> |
| Does ghost code change the program? | not the behaviour of any of 467 targets |

## Folders

| Folder | What it has |
|---|---|
| `src/twinrattle` | the harness: compiler (C), reference (R), interpreter (I) and rustc (X), generators, campaign, ghost code |
| `kfb` | the known-fault benchmark, one folder for each documented fault, with its program |
| `tv` | the translation validation in AnTT; `tv/example` is one pair that checks on its own |
| `data`, `results` | every measurement; `figures` has the tables made from them |
| `paper` | the text, and `claims.jsonl` with the runs behind each claim, and `runs.jsonl` with their records |

## Another compiler of Rattle

`python3 scripts/faults.py path/to/rattle` asks any compiler about 67 documented faults, in about two seconds, and needs only Python 3.11 and `rustc`. On 25 December 2026, 43 showed in the first release, and 28 in Rattle Foundation's preview 3 and in Guizo's alpha 3 (`data/forks`). Some of the programs have undefined behaviour on purpose: use a sandbox. `python -m twinrattle.forks` runs generated programs through another compiler; it needs the generator from a built Rattle.

## Running it

It needs its sibling folders `rattle-lab` and `proved-but-wrong`, and a built Rattle at commit `3237c1496` in `../../rattle`. The artifact of the paper has all of this. It is the file `TR-artifact.tar.gz` of the paper's Zenodo record, [doi:10.5281/zenodo.25584310](https://doi.org/10.5281/zenodo.25584310); in the unpacked folder:

```
docker build -t tr-artifact -f workspaces/twinrattle/scripts/Dockerfile .
docker run --rm --network none tr-artifact
```

That repeats a sample of each kind of evidence, in about 25 minutes and 16 GB. `scripts/smoke.sh --no-r` leaves the slow reference out and takes seconds. The tests run with `uv run pytest`, and the tables with `python -m twinrattle.figures`.

One of the runs that the claims cite, the main part of the campaign (`01MAFGX38HS726WDJN2PNWECK8`), ends with signal 15: we stopped it when the machine's kernel hung. It writes whole batches only, the data were checked, and a later run went on from there.

## Licences

Code: [Apache-2.0](LICENSE). Our own data (`data`, `results`, the tables in `figures`, and the results in `tv` and `kfb`): [CC0 1.0](data/LICENSE); please cite the paper if you use them. The paper: [CC BY 4.0](paper/LICENSE). Quotations in `kfb` are from Rattle's documents, Copyright 2026 Anthropic PBC, Apache-2.0.

The work was done by AI agents (Claude Opus 5.5 and 5.6) under the author's direction, as the paper says. It isn't affiliated with or endorsed by Anthropic.
