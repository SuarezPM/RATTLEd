"""TR-T007: a 3-case reference batch builds into program_c and each case prints its //= trace."""
import re

import pytest

from twinrattle import batch, build_c, build_mir, execute

H = build_mir.RATTLE_DIR / "reference" / "tests"


@pytest.mark.skipif(not (build_mir.RATTLE_DIR / "bazel-bin/library/std/std.rts").exists(), reason="needs library code artifacts")
def test_three_cases(tmp_path):
    progs = [p for p in sorted((H / "programs").glob("*/*.rt")) if "declared" not in p.read_text()][:3]
    main = batch.generate(progs, H / "helpers", tmp_path)
    r = build_c.build(main, tmp_path / "program_c")
    assert r.returncode == 0, r.stderr
    for i, p in enumerate(progs):
        o = execute.run_binary(tmp_path / "program_c", batch.selector(i), sandboxed=False)
        want = " ".join(l[3:].strip() for l in p.read_text().splitlines() if l.startswith("//= "))
        got = f"{o['stdout_excerpt']} returns {o['status']}"
        assert re.sub(r"\s+", "", got) == re.sub(r"\s+", "", want), (p.name, got, want)
