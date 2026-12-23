# RATTLEd: Rattle Studies

**We shook the proofs. Here's what fell out.**

[Rattle](https://github.com/anthropics/rattle) is a systems language in which a program builds only with machine-checked proofs, down to the machine code. These are studies of what those proofs say, what they rest on, and what gets past them. <!-- [tier: PROVED by each build] -->

This is an independent project. It isn't affiliated with or endorsed by Anthropic.

## Which paper is for you?

| If you ask | Read | In short |
|---|---|---|
| Does the compiler read my program as it is written? | [*TwinRattle*](twinrattle/paper/main.pdf) | 57,120 programs through four implementations: no fault that Rattle's documents don't list. And what such a silence is worth: the same tests show 77 of 120 known faults. |
| A project says "proved". What did it prove? | [*What Did You Prove?*](proved-but-wrong/paper/main.pdf) | Most contracts of public projects are tight. But of 37 programs, 35 promise nothing about what they do as a whole. <!-- [tier: TESTED] --> |
| Can agents write proved code, and is it right? | [*Proved, and Wrong*](https://github.com/SuarezPM/RattlDOOM/blob/main/paper/proved-and-wrong.pdf) | An agent ported Doom. With proofs of safety, the prover accepted 95 % of the changes that altered the game. With full contracts, on small functions, it accepted none. <!-- [tier: TESTED] --> |
| Then which rules should I ask for? | [*What Should We Ask?*](https://github.com/SuarezPM/RattlDOOM/blob/main/paper2/what-should-we-ask.pdf) | Twelve sensible rules of Doom, and the 169 wrong games that they still allow. |

The four look at one chain, from what somebody means to what the processor does. The last two live with the game, in [RattlDOOM](https://github.com/SuarezPM/RattlDOOM).

## Folders

| Folder | What it is |
|---|---|
| [`twinrattle`](twinrattle) | tests and translation validation of Rattle's front end |
| [`proved-but-wrong`](proved-but-wrong) | the study of contracts; the folder has its working title, and isn't the paper *Proved, and Wrong* |
| [`rattle-lab`](rattle-lab) | the tools that the studies share: a record for every run, a sandbox, checks of every claim |

## Repeating it

The artifact of each paper is a container that repeats a sample without a network; that is the easy way. Each is a file of its paper's Zenodo record: `TR-artifact.tar.gz` for *TwinRattle* ([doi:10.5281/zenodo.25584310](https://doi.org/10.5281/zenodo.25584310)) and `PB-artifact.tar.gz` for *What Did You Prove?* ([doi:10.5281/zenodo.25584308](https://doi.org/10.5281/zenodo.25584308)). To work on the code, put this repository beside a built Rattle, under the name `workspaces`, since the tools look for `../rattle`:

```
mkdir studies && cd studies
git clone https://github.com/anthropics/rattle && git -C rattle checkout 3237c1496
git clone https://github.com/SuarezPM/RATTLEd workspaces
```

Building Rattle takes hours; its own README says how.

## Licences

Code: [Apache-2.0](LICENSE). Our own data: CC0 1.0. Papers: CC BY 4.0. Short excerpts of other projects stay under their licences. Each folder's README has the details.

AI agents (Claude Opus 5.5 and 5.6) did the technical work under the author's direction; each paper says how.
