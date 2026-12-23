"""`lab artifact pack`: artifact-evaluation tarball (Art. X; OR-FR-015).

The tarball mirrors project_rattle: the repo and rattle-lab at HEAD, and the paths that the repo's `artifact.paths` lists (one a
line, from the root), so the code finds its toolchain where it always does. Paths of this machine become `/artifact`."""
import io
import json
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from . import ledger
from .paths import DATA, ROOT

INSIDE = "/artifact"  # where the Dockerfiles put it
KICK = """#!/bin/bash
# Kick-the-tires (<= 30 min).
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
bash workspaces/REPO/scripts/smoke.sh
echo "kick-the-tires: OK"
"""
README = """# {project} artifact

`workspaces/{repo}` has the code, the data and the paper, and `pinned-inputs.json` the toolchains and inputs of all runs.
{docker}
"""
DOCKER = """
```
docker build -t {tag} -f workspaces/{repo}/scripts/Dockerfile .
docker run --rm --network none {tag}
```
"""


def _copy(src: Path, dst: Path) -> None:
    """A link stays one if it is relative; others become what they point to."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_symlink() and not src.readlink().is_absolute():
        dst.symlink_to(src.readlink())
    elif src.is_dir():
        dst.mkdir(exist_ok=True)
        for p in src.iterdir():
            _copy(p, dst / p.name)
    else:
        shutil.copy2(src, dst)


def _checkout(repo: Path, dst: Path, only: list[str] = ()) -> None:
    tar = subprocess.run(["git", "-C", str(repo), "archive", "HEAD", *only], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(dst, filter="data")


def _redact(tree: Path, root: Path) -> list[str]:
    """Returns the binaries that named the user's folder. Theirs is overwritten by one of the same length, so they still run."""
    home, binaries = str(Path.home()).encode(), []
    for p in tree.rglob("*"):
        if p.is_file() and not p.is_symlink():
            data = p.read_bytes()
            if b"\0" in data:
                new = data.replace(home, b"/home/".ljust(len(home), b"x"))
                binaries += [str(p.relative_to(tree))] * (new != data)
            else:
                new = data.replace(str(root).encode(), INSIDE.encode()).replace(home, b"~")
                for k in range(len(home) - 1, len(b"/home/") + 2, -1):  # a message that was cut inside the name
                    new = new.replace(home[:k] + b'"', b'~"')
            if new != data:
                p.write_bytes(new)
    return binaries


def pack(project: str, repo: Path | None = None, out: Path | None = None, root: Path = ROOT, records: list | None = None) -> Path:
    repo = repo or root / "workspaces" / {"PB": "proved-but-wrong", "TR": "twinrattle", "RL": "rattloom", "OR": "rattle-lab"}[project]
    out = out or DATA / "artifacts" / f"{project}-artifact.tar.gz"
    out.parent.mkdir(parents=True, exist_ok=True)
    runs = ledger.find(lambda r: True, project) if records is None else records
    pinned = sorted({json.dumps(i, sort_keys=True) for r in runs for i in r.get("inputs", [])})
    tool = sorted({json.dumps(r["toolchain"], sort_keys=True) for r in runs})
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        t = Path(td) / f"{project}-artifact"
        t.mkdir()
        inside = t / "workspaces" / repo.name
        _checkout(repo, inside)
        if not (inside / "scripts" / "smoke.sh").exists():
            raise FileNotFoundError(f"{repo.name}/scripts/smoke.sh isn't committed")
        paths = (inside / "artifact.paths").read_text().splitlines() if (inside / "artifact.paths").exists() else []
        for line in (l.strip() for l in paths):
            if line.startswith("git:"):  # another repository at HEAD, or some folders of it
                other, *only = line[4:].split()
                _checkout(root / other, t / other, only)
            elif line and not line.startswith("#"):
                _copy((root / line).resolve(), t / line)
        docker = DOCKER.format(tag=f"{project.lower()}-artifact", repo=repo.name) if (inside / "scripts" / "Dockerfile").exists() else ""
        (t / "pinned-inputs.json").write_text(json.dumps({"toolchains": [json.loads(x) for x in tool], "inputs": [json.loads(x) for x in pinned], "runs": len(runs)}, indent=2))
        (t / "kick-the-tires.sh").write_text(KICK.replace("REPO", repo.name))
        (t / "kick-the-tires.sh").chmod(0o755)
        binaries = _redact(t, root)
        note = f"\nThe build machine's home folder is overwritten in {', '.join(binaries)}, so its hash isn't the pinned one.\n" if binaries else ""
        (t / "README-ARTIFACT.md").write_text(README.format(project=project, repo=repo.name, docker=docker) + note)
        files = [p for p in sorted(t.rglob("*")) if p.is_file() and not p.is_symlink()]
        (t / "SHA256SUMS").write_text("".join(f"{ledger.sha256_file(p)}  {p.relative_to(t)}\n" for p in files))
        with tarfile.open(out, "w:gz", compresslevel=6) as tar:
            tar.add(t, arcname=t.name, filter=lambda i: i.replace(uid=0, gid=0, uname="", gname="", deep=False))
    return out
