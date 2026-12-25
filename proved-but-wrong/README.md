# What Did You Prove?

A study of what the contracts of public [Rattle](https://github.com/anthropics/rattle) projects say, in the language's first days. The folder and the tool (`pbw`) have the working title *Proved but Wrong*; that isn't the paper *Proved, and Wrong*, which is about [RattlDOOM](https://github.com/SuarezPM/RattlDOOM). The paper is in [paper/main.pdf](paper/main.pdf):

> Pablo M. Suárez. *What Did You Prove? Specifications in the First Days of a Language with Proofs.* Preprint, 2026. [doi:10.5281/zenodo.25584307](https://doi.org/10.5281/zenodo.25584307)

**Correction, 25 December 2026.** Version 1 of the paper says that the prover refused 3,893 of 4,843 changes (80.4 %). 83 of those never reached the prover: 72 don't compile, and for 11 our tool gave a function's name that `.dev` doesn't know. They are in `data/mutants.not-judged.jsonl`. 18 more changed a `prove!`, and so no program (`data/mutants.in-proofs.jsonl`). Without both it refused 3,792 of 4,742 (80.0 %). Version 2 has the right count. It also has a new study of what 288 of the refusals show: `notes/REFUSALS-PLAN.md` is its plan with every later change, `src/pbw/refusals.py` the harness, and `data/refusals.v1.jsonl` each answer with its certificate.

## Folders

| Folder | What it has |
|---|---|
| `src/pbw` | the tools: index, lint, probe for empty contracts, mutants, differential tests, claims, restatement |
| `calibration` | 42 planted defects and 7 controls, with the answer key |
| `data`, `results` | every measurement and label; `figures` has the tables made from them |
| `paper` | the text, and `claims.jsonl` with the runs behind each claim, and `runs.jsonl` with their records |

`data/probe.v1.before-header-fix.jsonl` is kept on purpose: it is the run that the paper's section on corrections speaks of, and isn't used.

## Running it

It needs its sibling folder `rattle-lab`, and a built Rattle at commit `3237c1496` in `../../rattle`. The artifact of the paper has both. It is the file `PB-artifact.tar.gz` of the paper's Zenodo record, [doi:10.5281/zenodo.25584307](https://doi.org/10.5281/zenodo.25584307); in the unpacked folder:

```
docker build -t pb-artifact -f workspaces/proved-but-wrong/scripts/Dockerfile .
docker run --rm --network none pb-artifact
```

That repeats the lint on the planted defects and one certificate with its control, in seconds. `scripts/theorem.py` proves a crate that depends on the library alone, without Bazel. The tests run with `uv run pytest`, and the tables with `python -m pbw.figures`.

Two of the runs that the claims cite don't end with 0. `01MAHC8ACFBQWRM0185GN8XH5A` ends with signal 15: we stopped that probe when we found the fault that the paper describes, and kept only the projects that it doesn't touch. `01MAG9SH8H9R4SM457FCRC121V` ends with 1: of 49 requests to DeepSeek three got no answer. A second run asked for those again and got two; the case K3-08 timed out each time. It is one that Rattle refuses to build, so it is not among the 35 planted defects that the paper counts.

## Licences

Code: [Apache-2.0](LICENSE). Our own data (`data`, `results`, the tables in `figures`, and the labels and answers): [CC0 1.0](data/LICENSE); please cite the paper if you use them. The paper: [CC BY 4.0](paper/LICENSE).

The data name public projects by commit and quote short pieces of them: sentences of their documents, contract clauses and changed lines. Those pieces stay under their projects' licences. The programs in `calibration/hosts` are from Rattle's tests, see [ATTRIBUTION.md](calibration/hosts/ATTRIBUTION.md).

The labels are judgements by AI models and an agent, not by people, and can be wrong. If one is unfair to your project, open an issue and it will be corrected.

The work was done by AI agents (Claude Opus 5.5 and 5.6) under the author's direction, as the paper says. It isn't affiliated with or endorsed by Anthropic or by the projects.
