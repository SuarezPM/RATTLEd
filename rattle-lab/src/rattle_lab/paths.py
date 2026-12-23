"""Filesystem layout. ROOT is project_rattle; DATA is the private data root workspaces/lab."""
import os
from pathlib import Path

ROOT = Path(os.environ.get("LAB_ROOT") or Path(__file__).resolve().parents[4])
DATA = Path(os.environ.get("LAB_DATA") or ROOT / "workspaces" / "lab")
RATTLE = ROOT / "rattle"
SCHEMAS = Path(__file__).resolve().parent / "schemas"
SDD_CONTRACTS = ROOT / "sdd" / "specs" / "000-orchestrator" / "contracts"


def ledger_file(project: str) -> Path:
    return DATA / "ledger" / f"{project}.jsonl"


def hashes_file() -> Path:
    return DATA / "toolchain" / "hashes.json"
