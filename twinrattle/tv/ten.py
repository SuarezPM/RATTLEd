"""TR-T037: a batch of small programs of the reference's own tests, for functions of ten programs or more. Usage: ten.py OUT [N]
Takes the N smallest programs with at least two functions of their own that R, C and I all agree on, so nothing is chosen by how it proves."""
import json
import re
import sys
from pathlib import Path

from twinrattle import batch
from twinrattle.build_r import H, RATTLE_DIR

out, n = Path(sys.argv[1]).resolve(), int(sys.argv[2]) if len(sys.argv) > 2 else 16
data = Path(__file__).resolve().parents[1] / "data"
rows = lambda f: {r["case"]: r for r in map(json.loads, (data / f).read_text().splitlines())}
r, c = rows("reference.r.v1.jsonl"), rows("reference.v1.jsonl")
good = [k for k in r if r[k]["R"].get("match") and not r[k]["R"].get("skipped") and k in c and c[k]["C"].get("match") and c[k]["I"].get("match")]
size = lambda p: len(p.read_text().splitlines())
programs = [H / "programs" / k for k in good]
programs = sorted((p for p in programs if len(re.findall(r"^\s*(?:pub )?(?:const )?fn ", p.read_text(), re.M)) >= 2), key=lambda p: (size(p), p.name))[:n]
batch.generate(programs, H / "helpers", out)
batch.crates_file(RATTLE_DIR / "library", H / "helpers" / "declared" / "lib.rt", out)
(out / "programs.json").write_text(json.dumps([str(p.relative_to(H / "programs")) for p in programs], indent=1) + "\n")
print(len(good), "agree;", [(p.name, size(p)) for p in programs])
