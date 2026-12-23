"""`lab finding dedupe`: search the three known-fault lists and upstream issues (read-only)."""
import json
import subprocess

from .paths import ROOT

SOURCES = {
    "threat_model": ROOT / "rattle" / "rattle" / "docs" / "THREAT_MODEL_DETAILS.md",
    "reference_readme": ROOT / "rattle" / "rattle" / "reference" / "README.md",
    "antt_soundness": [ROOT / "rattle" / "antt" / "docs" / "soundness-record.md", ROOT / "rattle" / "antt" / "docs" / "soundness-ledger.md"],
}


def grep(keywords: list[str], files) -> str:
    files = files if isinstance(files, list) else [files]
    hits = []
    for f in files:
        if not f.exists():
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            low = line.lower()
            if all(k.lower() in low for k in keywords):
                hits.append(f"match:{f.relative_to(ROOT)}:{n}")
    return ";".join(hits[:10]) or "no-match"


def issues(query: str, run_gh: bool = True) -> str:
    if not run_gh:
        return "skipped"
    try:
        out = subprocess.run(["gh", "issue", "list", "-R", "anthropics/rattle", "--state", "all", "--search", query,
                              "--json", "number,title,url", "--limit", "20"], capture_output=True, text=True, timeout=60)
        if out.returncode != 0:
            return f"error:{out.stderr.strip()[:120]}"
        items = json.loads(out.stdout or "[]")
        return "none" if not items else ";".join(f"#{i['number']} {i['title'][:60]}" for i in items)
    except Exception as e:
        return f"error:{e}"


def dedupe(keywords: list[str], run_gh: bool = True) -> dict:
    d = {k: grep(keywords, v) for k, v in SOURCES.items()}
    q = " ".join(keywords)
    d["issues_query"] = q
    d["issues_result"] = issues(q, run_gh)
    return d
