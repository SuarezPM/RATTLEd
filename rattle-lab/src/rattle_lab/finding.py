"""Finding registry and lifecycle FSM (data-model.md §Finding state machine)."""
import datetime as dt
import fcntl
import json
from pathlib import Path

from . import ledger, schema
from .paths import DATA

TRANSITIONS = {
    "candidate": {"reproduced"},
    "reproduced": {"minimized"},
    "minimized": {"deduped"},
    "deduped": {"known", "new"},
    "new": {"drafted"},
    "drafted": {"approved"},
    "approved": {"filed"},
    "filed": {"acknowledged", "duplicate"},
    "acknowledged": {"fixed", "wontfix", "duplicate"},
    "known": set(), "fixed": set(), "wontfix": set(), "duplicate": set(), "invalid": set(),
}
AGENT_NAMES = {"agent", "claude", "lab", "bot", ""}


class GuardError(Exception):
    pass


def now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fdir(root: Path | None = None) -> Path:
    d = (root or DATA) / "findings"
    d.mkdir(parents=True, exist_ok=True)
    return d


def path(fid: str, root: Path | None = None) -> Path:
    return fdir(root) / f"{fid}.json"


def load(fid: str, root: Path | None = None) -> dict:
    return json.loads(path(fid, root).read_text())


def save(f: dict, root: Path | None = None) -> None:
    schema.validate("finding", f)
    path(f["finding_id"], root).write_text(json.dumps(f, indent=2, ensure_ascii=False) + "\n")


def new(project: str, title: str, cls: str, severity: str, run_ids: list[str] | None = None, by: str = "agent",
        root: Path | None = None, **extra) -> dict:
    d = fdir(root)
    with open(d / ".seq.lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        nums = [int(p.stem.split("-")[-1]) for p in d.glob(f"{project}-F-*.json")]
        fid = f"{project}-F-{(max(nums) + 1 if nums else 1):04d}"
        f = {"finding_id": fid, "project": project, "title": title, "class": cls, "severity": severity,
             "state": "candidate", "history": [{"to": "candidate", "at": now(), "by": by}], "run_ids": run_ids or [], **extra}
        save(f, root)
    return f


def guard(f: dict, to: str, root: Path | None = None, ledger_dir: Path | None = None) -> None:
    frm = f["state"]
    if to == "invalid":
        return
    if to not in TRANSITIONS.get(frm, set()):
        raise GuardError(f"illegal transition {frm} -> {to}")
    if to == "reproduced":
        runs = ledger.find(lambda r: r["run_id"] in f["run_ids"], ledger_dir=ledger_dir) if ledger_dir is not False else []
        outcomes = {json.dumps(r["exit_code"]) for r in runs}
        if len(f["run_ids"]) < 2 or (runs and len(runs) < 2) or len(outcomes) > 1:
            raise GuardError("reproduced needs >= 2 RunRecords with the same outcome")
    if to == "minimized":
        rp = f.get("reproducer") or {}
        if not rp or (rp.get("lines", 10**9) > 40 and not rp.get("irreducible_note")):
            raise GuardError("minimized needs a reproducer of <= 40 lines or an irreducible_note")
    if to == "deduped":
        dd = f.get("dedupe") or {}
        missing = [k for k in ("threat_model", "reference_readme", "antt_soundness", "issues_query", "issues_result") if not dd.get(k)]
        if missing:
            raise GuardError(f"deduped needs dedupe fields: {missing}")
    if to == "drafted":
        if not f.get("tiers") or not (fdir(root).parent / "drafts" / f"{f['finding_id']}.md").exists():
            raise GuardError("drafted needs tiers and drafts/<id>.md")
    if to in ("approved", "filed"):
        ap = f.get("approval") or {}
        if not ap.get("at") or ap.get("by", "").lower() in AGENT_NAMES:
            raise GuardError("approved/filed need approval.by (a human handle) and approval.at (Constitution Art. VII)")


def transition(fid: str, to: str, by: str = "agent", note: str = "", root: Path | None = None, ledger_dir=None) -> dict:
    f = load(fid, root)
    guard(f, to, root, ledger_dir)
    entry = {"from": f["state"], "to": to, "at": now(), "by": by}
    if note:
        entry["note"] = note
    f["history"].append(entry)
    f["state"] = to
    save(f, root)
    return f


def all_findings(root: Path | None = None) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(fdir(root).glob("*-F-*.json"))]
