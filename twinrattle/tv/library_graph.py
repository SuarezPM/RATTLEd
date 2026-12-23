"""TR-T037: every item of both sides, reached from `main` or not, with its path. Usage: library_graph.py WORK ALL.terms NAMES OUT.json
As graph.py, whose output has only what one program reaches. The library is in every program, so this is the larger population."""
import json
import sys
from pathlib import Path

from graph import compiler, name_reference, reference

work = Path(sys.argv[1]).resolve()
c, r = compiler(Path(sys.argv[2]), Path(sys.argv[3])), reference(work)
traits = name_reference(work, r)
json.dump({"compiler": c, "reference": r, "traits": traits}, open(sys.argv[4], "w"), ensure_ascii=False)
print(len(c), "items of the compiler,", len(r), "of the reference")
