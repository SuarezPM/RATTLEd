"""Toolchain: bootstrap wrapper, hashes, community-hash comparison, smoke runs."""
import json
import subprocess
from pathlib import Path

from . import ledger
from .paths import ROOT, hashes_file

RATTLE_DIR = ROOT / "rattle" / "rattle"
ARTIFACTS = {
    "rattle_sha256": RATTLE_DIR / "build" / "rattle",
    "antt_sha256": RATTLE_DIR / "build" / "cargo" / "release" / "antt",
    "antt_core_sha256": ROOT / "rattle" / "antt" / "target" / "release" / "antt-core",
    "x86_run_sha256": ROOT / "rattle" / "x86-model" / "x86-run" / ".lake" / "build" / "bin" / "x86-run",
}


def bootstrap_argv(resume: bool = False, given: str | None = None) -> list[str]:
    """`lab run` argv for OR-T014. `--resume` re-runs without deleting build/ (bootstrap.sh keeps build/cargo)."""
    return ["lab", "run", "--project", "OR", "--task", "OR-T014", "--kind", "toolchain.bootstrap", "--lane", "heavy",
            "--mem-gib", "36", "--trust", "trusted", "--timeout", str(8 * 3600), "--cwd", str(RATTLE_DIR),
            "--output", str(RATTLE_DIR / "build" / "rattle"), "--", "./bootstrap.sh", *([given] if given else [])]


def bazel_version() -> str | None:
    try:
        return subprocess.run(["bazel", "--version"], cwd=RATTLE_DIR, capture_output=True, text=True, timeout=120).stdout.split()[-1]
    except Exception:
        return None


def hashes() -> dict:
    f = hashes_file()
    data = json.loads(f.read_text()) if f.exists() else {}
    for key, path in ARTIFACTS.items():
        if path.is_file():
            data[key] = ledger.sha256_file(path)
            data[key.replace("_sha256", "_path")] = str(path)
    bv = bazel_version()
    if bv:
        data["bazel_version"] = bv
    data["rattle_commit"] = subprocess.run(["git", "-C", str(ROOT / "rattle"), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    return data


def compare(prefix: str, suffix: str) -> str:
    h = (json.loads(hashes_file().read_text()) if hashes_file().exists() else {}).get("rattle_sha256")
    if not h:
        return "unknown"
    return "match" if h.startswith(prefix) and h.endswith(suffix) else "mismatch"


SMOKE = [
    ("toolchain.smoke.cat", str(RATTLE_DIR), ["bash", "-c", "set -o pipefail; echo hello | bazel run --repository_cache=" + str(ROOT / "workspaces/lab/toolchain/bazel-repo-cache") + " --disk_cache=" + str(ROOT / "workspaces/lab/toolchain/bazel-disk-cache") + " //tests/programs/cat 2>/tmp/lab-smoke-cat.err | grep -qx hello"]),
    ("toolchain.smoke.antt", str(ROOT / "rattle" / "antt"), ["bash", "-c", "../rattle/build/cargo/release/antt check --allow-holes docs/primer"]),
    ("toolchain.smoke.rattle-help", str(RATTLE_DIR), ["bash", "-c", "test $(build/rattle --help 2>&1 | grep -cE '^ +(build|mir|interpret) ') -eq 3"]),
    ("toolchain.smoke.x86-run", str(ROOT / "rattle" / "x86-model" / "x86-run"), ["bash", "-c", "$HOME/.elan/bin/lake build >/dev/null && .lake/build/bin/x86-run ../x86-user/examples/hello"]),
]
