"""Append-only JSONL ledgers (one per project) plus a rebuildable SQLite index."""
import fcntl
import hashlib
import json
import sqlite3
from pathlib import Path

from . import schema
from .paths import DATA, ROOT, ledger_file

PROJECTS = ("OR", "PB", "TR", "RL")


def append(record: dict, path: Path | None = None) -> None:
    schema.validate("run-record", record)
    path = path or ledger_file(record["project"])
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n"
    with open(path, "a", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            fh.write(line)
            fh.flush()
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def records(project: str | None = None, ledger_dir: Path | None = None):
    base = ledger_dir or DATA / "ledger"
    for p in (project,) if project else PROJECTS:
        f = base / f"{p}.jsonl"
        if not f.exists():
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                yield f, n, line


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(ledger_dir: Path | None = None, rehash: bool = False) -> list[str]:
    problems = []
    seen = set()
    for f, n, line in records(ledger_dir=ledger_dir):
        where = f"{f.name}:{n}"
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as e:
            problems.append(f"{where}: not JSON ({e})")
            continue
        for err in schema.errors("run-record", rec):
            problems.append(f"{where}: {err}")
        rid = rec.get("run_id")
        if rid in seen:
            problems.append(f"{where}: duplicate run_id {rid}")
        seen.add(rid)
        if f.stem != rec.get("project"):
            problems.append(f"{where}: project {rec.get('project')} in {f.name}")
        if rehash:
            for out in rec.get("outputs", []):
                p = Path(out["path"])
                p = p if p.is_absolute() else ROOT / p
                if p.exists() and p.is_file() and sha256_file(p) != out["sha256"]:
                    problems.append(f"{where}: output changed since run: {out['path']}")
    return problems


def reindex(db: Path | None = None) -> int:
    db = db or DATA / "ledger" / "index.sqlite"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.execute("create table runs(run_id text primary key, project, task_id, kind, started_at, wall_s, lane, exit_code, verdict, json)")
    count = 0
    for _, _, line in records():
        r = json.loads(line)
        con.execute("insert or replace into runs values(?,?,?,?,?,?,?,?,?,?)",
                    (r["run_id"], r["project"], r["task_id"], r["kind"], r["started_at"], r["wall_s"], r["lane"], str(r["exit_code"]), r["verdict"], line))
        count += 1
    con.commit()
    con.close()
    return count


def find(pred, project: str | None = None, ledger_dir: Path | None = None) -> list[dict]:
    out = []
    for _, _, line in records(project, ledger_dir):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if pred(r):
            out.append(r)
    return out
