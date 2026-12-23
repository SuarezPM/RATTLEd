"""KFB reference batches until one makes a program: an item whose `main` stage0 skips has its answer and leaves the batch,
since the program can't be linked without it. Usage: kfb_rounds.py WORK KFB-…"""
import json
import sys
from pathlib import Path

from twinrattle import kfb

work, ids = Path(sys.argv[1]), sys.argv[2:]
for n in range(1, 6):
    ms = kfb.run_reference([kfb.REPO / "kfb" / "items" / i for i in ids], work / f"round{n}")
    left = [m["kfb_id"] for m in ms if m["status"] == "todo"]
    for m in ms:
        if m["status"] != "todo":
            print(n, m["kfb_id"], m["status"], json.dumps(m["outcomes"]["R"], ensure_ascii=False)[:300], flush=True)
    if not left or len(left) == len(ids):
        break
    ids = left
print("left:", *left, ms[0]["outcomes"]["R"] if left else "")
