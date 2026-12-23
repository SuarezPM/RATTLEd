"""TR-T028 triage: re-classify campaign rows whose reference R ended in SIGTRAP (stage0's backend leaves the operation
out; rattle/bootstrap/BACKEND.md) with the rule campaign.r_batch now applies, and recount the metrics' classes.
Usage: python scripts/reclassify_sigtrap.py data/campaigns.jsonl data/campaigns.metrics.json"""
import json
import sys
from pathlib import Path

from twinrattle.campaign import r_unsupported
from twinrattle.classify import classify

rows_p, met_p = Path(sys.argv[1]), Path(sys.argv[2])
acc = lambda o: None if o is None else {**o, "accepted": bool(o.get("built"))}
rows, changed = [], 0
for line in rows_p.read_text().splitlines():
    r = json.loads(line)
    if r_unsupported(r.get("R")) and r["class"] not in ("reference-skipped",):
        r["R"]["refusal"] = "stage0 backend: SIGTRAP on an operation it leaves out (BACKEND.md)"
        cls, attr = classify(None, acc(r["C"]), r["I"], acc(r.get("X")), skipped=True)
        r["class"] = cls
        r.pop("attribution", None)
        if attr:
            r["attribution"] = attr
        changed += 1
    rows.append(r)
rows_p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
m = json.loads(met_p.read_text())
for src, v in m.items():
    mine = [r for r in rows if r["source"] == src]
    v["classes"] = {}
    for r in mine:
        v["classes"][r["class"]] = v["classes"].get(r["class"], 0) + 1
    v["divergences"] = sum(1 for r in mine if r["class"].startswith("TR-D") and r["class"] != "TR-D4")
met_p.write_text(json.dumps(m, indent=1))
print("re-classified", changed, {k: v["classes"] for k, v in m.items()})
