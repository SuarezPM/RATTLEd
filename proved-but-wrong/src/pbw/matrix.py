"""PB-T045: which technique ran on which entry, for gate G3. `python -m pbw.matrix` writes results/matrix.jsonl.

A technique counts as run also if it had nothing to ask (no function with a contract, no mutant). An entry is left out, with the reason,
if it can't be proved in our build or has no Rattle source of its own, since three of the four techniques need a proof to change."""
import json
from collections import Counter

from .calib import REPO
from .figures import MANIFEST, rows


def build() -> list[dict]:
    data = REPO / "data"
    ran = {
        "lint": {x["id"] for x in rows(data / "index.v1.jsonl")},
        "probe": {x["entry"] for f in data.glob("probe.v1*.jsonl") if "recheck" not in f.name for x in rows(f)},
        "mutation": {x["entry"] for f in data.glob("mutants.v1.?.jsonl") for x in rows(f) if not x.get("error")},
        "claims": {x["entry"] for x in rows(data / "claims.v1.jsonl") if "entry" in x},
    }
    out = []
    for m in rows(MANIFEST):
        e = m["id"]
        why = (f"build: {m['build_status']}" if m["build_status"] != "proved" else None) or (None if e in ran["lint"] else "no .rt source")
        out.append({"entry": e, "techniques": sorted(t for t, es in ran.items() if e in es)} | ({"excluded": why} if why else {}))
    return out


if __name__ == "__main__":
    m = build()
    (REPO / "results" / "matrix.jsonl").write_text("".join(json.dumps(r) + "\n" for r in m))
    print(Counter(r.get("excluded", "in") for r in m))
    for r in m:
        if not r.get("excluded") and len(r["techniques"]) < 4:
            print(r["entry"], "lacks", sorted({"lint", "probe", "mutation", "claims"} - set(r["techniques"])))
