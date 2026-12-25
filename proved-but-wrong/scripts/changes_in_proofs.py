"""Which of the sweep's changes lie in a `prove! { .. }` or a `ghost { .. }`: text for the prover, that no program runs.

    python scripts/changes_in_proofs.py      writes data/mutants.in-proofs.jsonl"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from pbw import mutate  # noqa: E402
from rattle_lab import corpus  # noqa: E402

latest = {}
for f in sorted((REPO / "data").glob("mutants.v1.[a-f].jsonl")):
    for r in map(json.loads, f.read_text().splitlines()):
        if r.get("rows"):
            latest[r["entry"]] = r["rows"]
away = {(r["entry"], r["mutant_id"]) for r in map(json.loads, (REPO / "data" / "mutants.not-judged.jsonl").read_text().splitlines())}
out, lost, seen = [], Counter(), 0
for ce in corpus.load("v1"):
    want = {r["mutant_id"]: r for r in latest.get(ce["id"], []) if r["status"] != "not-judged" and (ce["id"], r["mutant_id"]) not in away}
    if not want:
        continue
    co = corpus.checkout(ce)
    root, _ = corpus.module_root(co, ce["build"].get("module") or ce["name"])
    for p in sorted(root.rglob("*.r[st]")) + sorted(root.rglob("*.rt")):
        if not want or not p.is_file():
            continue
        src = p.read_text(errors="replace")
        spans = None
        for m in mutate.candidates(src, str(p.relative_to(root)), proofs=True):
            r = want.get(m.mutant_id)
            if r is None or r["line"] != m.line:
                continue
            del want[m.mutant_id]
            seen += 1
            spans = mutate.proof_spans(src) if spans is None else spans
            if any(a <= m.start < b for a, b in spans):
                out.append({"entry": ce["id"], "mutant_id": m.mutant_id, "status": r["status"], "tests": r.get("tests"), "line": m.line, "op": m.op, "original": m.original, "replacement": m.replacement})
    lost[ce["id"]] += len(want)
(REPO / "data" / "mutants.in-proofs.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))
print("located", seen, "not located", {k: v for k, v in lost.items() if v})
print(len(out), Counter((r["status"], r["tests"]) for r in out), Counter(r["entry"] for r in out).most_common(8))
ids = {(r["entry"], r["mutant_id"]) for r in out}
s = [x for x in json.loads((REPO / "data" / "refusals.sample.json").read_text()) if (x["entry"], x["mutant_id"]) in ids]
print("in the sample:", [(x["mutant_id"], x["goal"]) for x in s])
