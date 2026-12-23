"""TR-T033: builds Rattle's own `compiler/cli/listing` (MIR → AnTT terms) with `rattle build --unproved`, in one step.
Usage: build_listing.py LISTING.crates WITHOUT-ANTT OUTPUT — the first as `bootstrap/recheck/listing.sh` computes it."""
import subprocess
import sys
from pathlib import Path

from twinrattle import build_c

libs = {"core", "os", "access", "heap", "global", "alloc", "std"}
args = []
for line in Path(sys.argv[1]).read_text().splitlines():
    name, root, *below = line.split()
    if name in libs:
        continue
    if name == "antt":
        root = str(Path(sys.argv[2]) / "lib.rt")
    # a crate sees what its dependencies need too, as rules.bzl passes them
    args.append((name, root, below))
order = [n for n, _, _ in args]
full: dict[str, list[str]] = {}
for n, _, below in args:
    seen = []
    for b in below:
        for x in [*full.get(b, []), b]:
            if x not in seen:
                seen.append(x)
    full[n] = seen
libdeps = build_c.LIBS
cmd = [str(build_c.RATTLE), "build", "--crate-name", "listing", "--output", sys.argv[3], "--unproved", "-O3", *build_c.LC, *build_c.library_args()]
cmd += [",".join([f"{n}={r}", *[l for l in libdeps], *[b for b in full[n] if b not in libs]]) for n, r, _ in args]
r = subprocess.run(cmd, capture_output=True, text=True)
print(r.returncode, r.stderr[-3000:])
sys.exit(r.returncode)
