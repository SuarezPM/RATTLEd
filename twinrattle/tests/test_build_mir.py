"""TR-T008: on a 3-case reference batch, the interpreter reproduces each case's //= expectations."""
import re
from pathlib import Path

import pytest

from twinrattle import batch, build_mir

H = build_mir.RATTLE_DIR / "reference" / "tests"


@pytest.mark.skipif(not build_mir.RATTLE.exists(), reason="needs the bootstrapped compiler (G0)")
def test_three_cases(tmp_path):
    progs = [p for p in sorted((H / "programs").glob("*/*.rt")) if "declared" not in p.read_text()][:3]
    batch.generate(progs, H / "helpers", tmp_path)
    libs = build_mir.library(tmp_path)
    for i, p, err in build_mir.per_case(tmp_path, 3):
        assert p is not None, err
        r = build_mir.interpret(libs, p, tmp_path / f"out{i}.txt")
        want = " ".join(l[3:].strip() for l in progs[i].read_text().splitlines() if l.startswith("//= "))
        got = " ".join(r["stdout"].decode().split() + r["ended"].replace("returned", "returns").split())
        assert re.sub(r"\s+", "", got) == re.sub(r"\s+", "", want), (progs[i].name, got, want)
