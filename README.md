<a href="https://github.com/SuarezPM/RattlDOOM/blob/main/paper2/what-should-we-ask.pdf"><img src="media/rattled.svg" width="100%" alt="RATTLEd, written in 176 black blocks on yellow. Something shakes the word, 169 blocks fall to the floor and 7 stay where they were, one in each letter"></a>

**We shook the proofs. Here's what fell out.**

The word has 176 blocks, one for each change that alters a proved game of Doom. With twelve rules of the game proved, the prover still lets 169 of them fall through. It holds seven.

<a href="https://doi.org/10.5281/zenodo.25584310"><img src="media/badge-twinrattle.svg" height="26" alt="TwinRattle, doi 10.5281/zenodo.25584310"></a>
<a href="https://doi.org/10.5281/zenodo.25584307"><img src="media/badge-whatproved.svg" height="26" alt="What Did You Prove?, doi 10.5281/zenodo.25584307"></a>
<a href="#repeating-it"><img src="media/badge-artifact.svg" height="26" alt="Repeat it: two containers, no network"></a>

[Rattle](https://github.com/anthropics/rattle) is a systems language in which a program builds only with machine-checked proofs, down to the machine code. These are studies of what those proofs say, what they rest on, and what gets past them. <!-- [tier: PROVED by each build] -->

This is an independent project. It isn't affiliated with or endorsed by Anthropic.

## The prover stops what you ask it to stop

<a href="https://github.com/SuarezPM/RattlDOOM/blob/main/paper2/what-should-we-ask.pdf">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/scale-dark.svg">
  <img src="media/scale-light.svg" width="100%" alt="Changed programs run at the prover in four lanes. Asked only for safety it stops 9 of 179, with twelve rules 7 of 176, with the contracts of 37 public projects 3,792 of 4,742, and with a full contract 241 of 241">
</picture>
</a>

We broke proved programs on purpose and asked the prover again. Each lane shows 25 blocks in the measured proportion. The lanes aren't one experiment: the first two and the last count only changes that alter what the program does, and the third counts every change that the prover judged, also harmless ones. <!-- [tier: TESTED] -->

## Four papers, one chain

They follow a program from what somebody means to what the processor does.

| If you ask | Read | In short |
|---|---|---|
| Which rules should I ask for? | [*What Should We Ask?*](https://github.com/SuarezPM/RattlDOOM/blob/main/paper2/what-should-we-ask.pdf) | Twelve sensible rules of Doom, and the 169 wrong games that they still allow. |
| A project says "proved". What did it prove? | [*What Did You Prove?*](proved-but-wrong/paper/main.pdf) | The prover refused 80 % of small changes to public projects, and in a sample nine of ten refusals were the contract's or the language's, not the old proof's. What a whole program does is another matter. <!-- [tier: TESTED] --> |
| Does the compiler read my program as it is written? | [*TwinRattle*](twinrattle/paper/main.pdf) | 57,120 programs through up to four implementations: no fault that Rattle's documents don't list. |
| Can agents write proved code, and is it right? | [*Proved, and Wrong*](https://github.com/SuarezPM/RattlDOOM/blob/main/paper/proved-and-wrong.pdf) | An agent ported Doom to a language that it had never seen. The language wasn't the hard part. <!-- [tier: TESTED] --> |

The first and the last live with the game, in [RattlDOOM](https://github.com/SuarezPM/RattlDOOM).

## Does the contract forbid it, or did only the proof break?

A proof that breaks may just be too old. So we asked for each of 1,450 bugs planted in the libraries of the [Rattle Foundation](https://github.com/rattle-foundation/rattle) which of the two it is. **The contract forbids 1,336 of them. It allows 30**, each with a proof of the wrong code, and 84 stay open. In nine of the 30, a reader of HTTP requests never ends, and the prover accepts it, since nobody had asked. [The study](stack-contracts), [four pages](stack-contracts/paper/main.pdf), [doi:10.5281/zenodo.25697925](https://doi.org/10.5281/zenodo.25697925). <!-- [tier: TESTED] -->

## Proved functions, silent programs

<a href="proved-but-wrong/paper/main.pdf">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/main-dark.svg">
  <img src="media/main-light.svg" width="100%" alt="37 blocks in a row, one for each public program. Two are filled">
</picture>
</a>

Of 37 public programs, 35 have a `main` that promises nothing about what the program does as a whole. Their functions may have good contracts. Nobody has said what they add up to. <!-- [tier: TESTED] -->

## What a silent test is worth

<a href="twinrattle/paper/main.pdf">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/faults-dark.svg">
  <img src="media/faults-light.svg" width="100%" alt="120 blocks, one for each fault or gap that Rattle's documents list. 77 are filled">
</picture>
</a>

Our tests found no fault of the compiler that its documents don't list. So we asked what they would have missed, and gave them the 120 faults and gaps that the documents do list. They show 77. <!-- [tier: TESTED] -->

## Corrections

**25 December 2026, *What Did You Prove?*, version 1.** We counted 83 changes as refused that the prover never judged: 72 don't compile, and in 11 cases our tool asked for a function by a wrong name. 18 more changed a note to the prover, and no program. The right count is 3,792 of 4,742 (80.0 %), not 3,893 of 4,843 (80.4 %). Version 2 has it. (For some hours this page said 3,810 of 4,760, before we saw the 18.)

**The same day, what a refusal means.** A refusal may only mean that the old proof broke, and version 1 didn't say so. So we asked again about 288 refusals, drawn at random. For 259 (90 %) a checked certificate shows that no proof can exist, 5 only needed another proof, and 24 stay open. Section 6.3 of the paper says how. <!-- [tier: TESTED] -->

**1 January 2027, `faults.py`.** The script counted one fault too many in Rattle Foundation's preview 3 and in Guizo's alpha 3: 28 of the 67 show, not 29. In the first release KFB-008 was itself a refusal, with a misleading error, so the script took any refusal for the fault. Both of those compilers refuse the program on purpose, and say so. The count of the first release, 43, stays, and so do the papers. <!-- [tier: TESTED] -->

## Folders

| Folder | What it is |
|---|---|
| [`twinrattle`](twinrattle) | tests and translation validation of Rattle's front end |
| [`proved-but-wrong`](proved-but-wrong) | the study of contracts; the folder has its working title, and isn't the paper *Proved, and Wrong* |
| [`stack-contracts`](stack-contracts) | what the contracts of Rattle Foundation's libraries forbid, bug by bug |
| [`rattle-lab`](rattle-lab) | the tools that the studies share: a record for every run, a sandbox, checks of every claim |

## Repeating it

The artifact of each paper is a container that repeats a sample without a network; that is the easy way. Each is a file of its paper's Zenodo record: `TR-artifact.tar.gz` for *TwinRattle* ([doi:10.5281/zenodo.25584310](https://doi.org/10.5281/zenodo.25584310)) and `PB-artifact.tar.gz` for *What Did You Prove?* ([doi:10.5281/zenodo.25584307](https://doi.org/10.5281/zenodo.25584307)). To work on the code, put this repository beside a built Rattle, under the name `workspaces`, since the tools look for `../rattle`:

```bash
mkdir studies && cd studies
git clone https://github.com/anthropics/rattle && git -C rattle checkout 3237c1496
git clone https://github.com/SuarezPM/RATTLEd workspaces
```

Building Rattle takes hours; its own README says how.

## Licences

Code: [Apache-2.0](LICENSE). Our own data: CC0 1.0. Papers: CC BY 4.0. Short excerpts of other projects stay under their licences. Each folder's README has the details.

AI agents (Claude Opus 5.5 and 5.6) did the technical work under the author's direction; each paper says how.
