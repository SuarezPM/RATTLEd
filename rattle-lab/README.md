# rattle-lab

Shared tooling for the Rattle research program (features 000–003). It gives every experiment provenance, isolation and a lifecycle; it contains no research of its own.

## Install

```sh
uv sync            # Python 3.13; deps: jsonschema (runtime), pytest (dev)
uv run lab --help
uv run pytest -q
```

Data lives in `../lab/` (ledgers, findings, drafts, corpus, locks, toolchain hashes). Override with `LAB_ROOT` / `LAB_DATA`.

## Commands

| Command | Purpose |
|---|---|
| `lab run --project P --task ID --kind K --lane L --trust T -- argv` | Run with a RunRecord appended to `ledger/<P>.jsonl`. `--trust untrusted` forces the bwrap sandbox (no network, memory cap). `--detach`, `--dry-run`, `--timeout`, `--metric k=v`. |
| `lab ledger verify [--rehash]` / `reindex` / `tail P` | Schema check, output re-hash, SQLite index. |
| `lab doctor [--strict]` | Host and toolchain readiness. |
| `lab toolchain bootstrap|hashes|compare-hash|smoke` | Bootstrap wrapper, SHA-256 of the toolchain, community-hash comparison, 4 smoke runs. |
| `lab finding new|show|list|set|transition|dedupe|draft|sync` | Findings and their FSM; nothing reaches `approved`/`filed` without a human approval. |
| `lab corpus sync|wrappers|build|matrix` | Pin rattle-index entries, Bazel wrappers, sandboxed builds, the build matrix. |
| `lab gate check|require Gn`, `lab status` | Gates G0–G6 evaluated from data; weekly status. |
| `lab paper init`, `lab claims lint|verify`, `lab artifact pack` | Paper skeleton, claim discipline, artifact tarball. |

## Schemas

`src/rattle_lab/schemas/` holds byte-identical copies of `sdd/specs/000-orchestrator/contracts/*.schema.json` (RunRecord, Finding, CorpusEntry, Claim); a test enforces the equality.

## Rules it enforces (summary of the Constitution)

- Every number in a paper comes from a RunRecord (Art. III); inputs and toolchains are pinned by hash (Art. IV).
- Untrusted code runs only inside `bwrap` with no network and a cgroup memory cap (Art. V).
- One heavy job at a time (`flock`), at most two medium jobs.
- Public actions are drafts in `../lab/OUTBOX.md` until a person sends them (Art. VII).
- Claims carry a tier: PROVED, TESTED or TRUSTED (Art. II).

## License

Apache-2.0.
