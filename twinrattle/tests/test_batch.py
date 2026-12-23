"""TR-T006 golden test: batch.generate equals run.sh's own generation on 3 reference programs."""
import subprocess
from pathlib import Path

from twinrattle import batch

HERE = Path(__file__).resolve().parents[3] / "rattle/rattle/reference/tests"


def run_sh_generate(programs, out: Path):
    """Execute exactly run.sh's generation block (lines that build cases/), without stage0."""
    script = Path(HERE / "run.sh").read_text().split("\n")
    start = next(i for i, l in enumerate(script) if l.startswith("mkdir cases"))
    end = next(i for i, l in enumerate(script) if l.startswith("} > cases/main.rt"))
    block = "\n".join(script[start:end + 1])
    arr = " ".join(f'"{p}"' for p in programs)
    bash = f'set -euo pipefail\nhere="{HERE}"\nprograms=({arr})\n{block}\n'
    subprocess.run(["bash", "-c", bash], cwd=out, check=True)


def test_golden(tmp_path):
    progs = sorted((HERE / "programs").glob("*/*.rt"))
    with_helpers = [p for p in progs if "\nmod " in "\n" + p.read_text()][:1]
    picks = (with_helpers + [p for p in progs if p not in with_helpers])[:3]
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    run_sh_generate(picks, tmp_path / "a")
    batch.generate(picks, HERE / "helpers", tmp_path / "b")
    fa = sorted(p.relative_to(tmp_path / "a") for p in (tmp_path / "a").rglob("*") if p.is_file())
    fb = sorted(p.relative_to(tmp_path / "b") for p in (tmp_path / "b").rglob("*") if p.is_file())
    assert fa == fb and len(fa) >= 4
    for f in fa:
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes(), f
