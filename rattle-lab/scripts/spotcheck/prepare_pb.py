"""Copies of the crates of PB-F-0001 and PB-F-0003, edited as their issues say. Run in proved-but-wrong's environment."""
import json
import subprocess
import sys
from pathlib import Path

from pbw import sandbox_copy as sc
from rattle_lab import corpus

work = Path(sys.argv[1])
ISSUES = {
    "cycles": ("rattle-cycles@96ce32884aab", "src/split.rt", "if fill_units < open_units { fill_units } else { open_units }",
               "ensures { (result ≤ open_units) × (result ≤ fill_units) }", "ensures { result ≡ min open_units fill_units }"),
    "orderbook": ("rattle-orderbook@f0eaf744bc61", "src/pricing.rt", "if requested < available { requested } else { available }",
                  "ensures { (result ≤ requested) × (result ≤ available) }", "ensures exact { result ≡ min requested available }"),
}
for name, (entry, file, body, clause, exact) in ISSUES.items():
    ce = next(e for e in corpus.load("v1") if e["id"].endswith(entry))
    for variant in ("published", "zero", "exact", "exact-zero"):
        d = work / name / variant
        wrap, root = sc.make_entry(ce, d)
        subprocess.run(["chmod", "-R", "u+w", str(root)], check=True)
        m = wrap / "MODULE.bazel"
        m.write_text(m.read_text().replace(str(work), "/work"))
        f = root / file
        s = f.read_text()
        for old, new in ([(body, "0")] if "zero" in variant else []) + ([(clause, exact)] if "exact" in variant else []):
            assert s.count(old) == 1
            s = s.replace(old, new)
        f.write_text(s)
