"""Builds a corpus program for `pbw diff` (tier TESTED: `rattle build --unproved -O3`), in the sandbox."""
import subprocess
from pathlib import Path

from rattle_lab import sandbox
from rattle_lab.paths import ROOT

RATTLE_DIR = ROOT / "rattle" / "rattle"
LIBRARY = (RATTLE_DIR / "bazel-bin" / "library").resolve()
DRIVERS = Path(__file__).parent / "drivers"
LIBS = ["core", "os", "access", "heap", "global", "alloc", "std"]


def program(checkout: Path, crates: list[tuple[str, str]], work: Path, extra: list[str] = ()) -> Path:
    """`crates` are (name, root file in the checkout), dependencies first; the last one has `main`."""
    work.mkdir(parents=True, exist_ok=True)
    args = [f"{c}={LIBRARY / c / c}.rti" + "".join("," + x for x in LIBS[:i]) for i, c in enumerate(LIBS)]
    args += [",".join([f"{n}={checkout / root}", *LIBS, *(m for m, _ in crates[:i])]) for i, (n, root) in enumerate(crates)]
    name = crates[-1][0]
    argv = [str(RATTLE_DIR / "build" / "rattle"), "build", "--crate-name", name, "--unproved", "-O3", *extra, "--output", f"/work/{name}",
            "--library-crates", ",".join(LIBS), *args]
    r = subprocess.run(sandbox.build(argv, work, mem_gib=8, ro=[checkout, LIBRARY, DRIVERS]), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[:800])
    return work / name


def run(exe: Path, data: bytes, args: list[str] = (), timeout: float = 600) -> subprocess.CompletedProcess:
    argv = sandbox.build([f"/work/{exe.name}", *args], exe.parent, mem_gib=4)
    return subprocess.run(argv, input=data, capture_output=True, timeout=timeout)
