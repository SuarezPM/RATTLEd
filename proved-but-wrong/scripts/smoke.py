"""Kick-the-tires (PB-T047): the lint on all calibration cases, and one probe certificate with its control. It exits with 1 if
anything isn't as the paper has it."""
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

import theorem
from pbw import calib

REPO = Path(__file__).resolve().parents[1]
ok = True


def say(what: str, good: bool, more: str = "") -> None:
    global ok
    ok &= good
    print(f"[{time.strftime('%H:%M:%S')}] {'ok  ' if good else 'FAIL'} {what} {more}", flush=True)


calib.build()
got, want = calib.run_lint(), json.loads((REPO / "data" / "calibration.lint.v1.json").read_text())
say(f"lint: the {len(calib.key())} calibration cases as recorded", json.loads(json.dumps(got)) == want, str(got["by_class"]))

# K1-09 with `ensures pbw_probe { ⊥ }`: its `requires` contradict each other, so ⊥ is proved, and with it any contract.
with tempfile.TemporaryDirectory(prefix="pb-smoke-") as td:
    crate = REPO / "calibration" / "certificate"
    r = theorem.prove(crate, "roots", Path(td) / "a.theorem")
    say("probe: `root` is proved to give ⊥", r.returncode == 0, r.stderr[-300:])
    control = Path(td) / "control"
    shutil.copytree(crate, control)
    lib = control / "src" / "lib.rt"
    clause = "    requires { specs.IsNonzero a → ⊥ }\n"
    assert clause in lib.read_text()
    lib.write_text(lib.read_text().replace(clause, "", 1))
    r = theorem.prove(control, "roots", Path(td) / "b.theorem")
    say("control: without the contradiction it is refused", r.returncode != 0 and "pbw_probe" in r.stdout + r.stderr, (r.stdout + r.stderr)[:200].replace("\n", " "))
sys.exit(not ok)
