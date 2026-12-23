"""Oracle C (TR-FR-002): `rattle build --unproved` of a batch crate against the library's Bazel-built artifacts.

Facts (verified 2026-12-20): `rattle build NAME=ROOT[,DEP]...` takes a built crate's `.rti` as ROOT and needs the files
beside it, including `.rts`, which only `bazel build --output_groups=code //library/<crate>` writes. The batch crate must
list every library crate as a dependency ("a dependency was built against a `core` that this crate isn't given").
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .build_mir import LC, LIBS, RATTLE, RATTLE_DIR


def library_args() -> list[str]:
    b = RATTLE_DIR / "bazel-bin" / "library"
    out = []
    for i, c in enumerate(LIBS):
        rti = b / c / f"{c}.rti"
        if not (b / c / f"{c}.rts").exists():
            raise FileNotFoundError(f"{c}.rts missing: bazel build --output_groups=code //library/{c}")
        out.append(",".join([f"{c}={rti}", *LIBS[:i]]))
    return out


def build(main: Path, out: Path, crate: str = "cases", edition: str | None = None) -> subprocess.CompletedProcess:
    """Compile and link the batch crate rooted at `main` into the executable `out`, with no proofs."""
    return subprocess.run([str(RATTLE), "build", "--crate-name", crate, "--output", str(out), "--unproved", *LC,
                           *(["--edition", f"{crate}/{edition}"] if edition else []),
                           *library_args(), ",".join([f"{crate}={main}", *LIBS])], capture_output=True, text=True)
