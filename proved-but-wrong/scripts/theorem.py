"""Prove a crate that depends on the library alone by the compiler itself, with no Bazel: theorem.py CRATE_DIR NAME OUTPUT [LIBRARY,...].

The options are those that rattle/bazel/dev.bzl writes, without `--trial`: the step ends with 0 only if every goal is proved."""
import re
import subprocess
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[3] / "rattle" / "rattle"


def logic() -> list[str]:
    """`--logic NAME=FOLDER` for each library of //bazel:logic, in its order."""
    build = (R / "bazel/BUILD.bazel").read_text()
    label = {name: lab for lab, name in re.findall(r'"//([\w/]+(?::\w+)?)": "(\w+)"', build)}
    folder = dict(re.findall(r'name = "(\w+)",\s+folder = "([\w/-]+)"', (R / "antt/BUILD.bazel").read_text()))
    out = []
    for line in (R / "bazel-bin/bazel/logic.hashes").read_text().splitlines():
        name = line.split()[0]
        lab = label[name]
        path = f"antt/{folder[lab[5:]]}" if lab.startswith("antt:") else "build/call-table" if name == "RattleCallTable" else lab
        out += ["--logic", f"{name}={path}/src"]
    return out


def command(crate: Path, name: str, output: Path, library: list[str], threads: int = 4) -> list[str]:
    below = [w for c in library for x, option in (("rti", "--interface"), ("rtc", "--codegen-interface"), ("contracts", "--contracts"))
             for w in (option, f"bazel-bin/library/{c}/{c}.{x}")]
    root = next(p for p in (crate / "src/lib.rt", crate / "src/main.rt") if p.exists())
    files = [w for folder, option in (("specs", "--spec"), ("proofs", "--antt")) for f in sorted((crate / folder).rglob("*.antt"))
             for w in (option, f"{f.relative_to(crate / folder)}={f}")]
    return ["build/rattle", "theorem", "--threads", str(threads), "--untracked", "--crate-name", name, "--output", str(output),
            "--logic-hashes", "bazel-bin/bazel/logic.hashes", "--checked-logic", "bazel-bin/bazel/checked_logic", *logic(),
            *below, *files, str(root)]


def prove(crate: Path, name: str, output: Path, library: list[str] = ["core"]) -> subprocess.CompletedProcess:
    return subprocess.run(command(crate.resolve(), name, output.resolve(), library), cwd=R, capture_output=True, text=True)


if __name__ == "__main__":
    r = prove(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), *(a.split(",") for a in sys.argv[4:5]))
    print(r.stdout + r.stderr)
    sys.exit(r.returncode)
