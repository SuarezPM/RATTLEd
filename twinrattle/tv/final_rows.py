"""TR-T037: one row for each function out of several passes over one program. Usage: final_rows.py GRAPH.json PROGRAM OUT.jsonl PASS…

PROGRAM is a name, or the programs.json of a batch (ten.py): then only the functions of `cases::caseN` count, each for its program.

A PASS is an output folder of rung_b.py, tried in that order: the first that proved a function counts. Each row gets the size of the
compiler's body: assignments and stores, tests, calls. `nontrivial` means arguments, and a test, a call or three assignments; the rest are
constants, moves, single operations and empty drop glue. `rechecked` says that antt-core accepted the pass's theorems (fresh.json)."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

graph, program, out = json.loads(Path(sys.argv[1]).read_text())["compiler"], sys.argv[2], Path(sys.argv[3])
batch = json.loads(Path(program).read_text()) if program.endswith(".json") else None
rows: dict[int, dict] = {}
for name in sys.argv[4:]:
    d = Path(name)
    core = json.loads((d / "fresh.json").read_text()) if (d / "fresh.json").exists() else None
    for r in map(json.loads, (d / "results.jsonl").read_text().splitlines()):
        if batch and not re.match(r"cases::case\d+::", r["path"]):
            continue
        if rows.get(r["id"], {}).get("status") != "proved" and (r["status"] == "proved" or r["id"] not in rows or rows[r["id"]]["status"] == "outside"):
            rows[r["id"]] = r | {"pass": d.name, "rechecked": bool(core and core["antt-core exit"] == 0 and not core["refused"]) and r["status"] == "proved"}
for r in rows.values():
    body = graph[str(r["id"])][2].split("body = ", 1)[1]
    count = lambda *w: len(re.findall(r"Syntax\.(?:" + "|".join(w) + r")\b", body))
    r["size"] = {"assignments": count("assign", "store"), "tests": count("cond", "switch"), "calls": count("call")}
    r["nontrivial"] = bool(r["parameters"]) and (r["size"]["tests"] > 0 or r["size"]["calls"] > 0 or r["size"]["assignments"] >= 3)
    r["program"] = batch[int(re.match(r"cases::case(\d+)", r["path"])[1])] if batch else program
out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()))
p = [r for r in rows.values() if r["status"] == "proved"]
print(Counter(r["status"] for r in rows.values()), "with arguments", sum(bool(r["parameters"]) for r in p), "nontrivial", sum(r["nontrivial"] for r in p),
      "tests", sum(r["size"]["tests"] > 0 for r in p), "calls", sum(r["size"]["calls"] > 0 for r in p), "rechecked", sum(r["rechecked"] for r in p), Counter(r["pass"] for r in p))
