"""Per-case execution of R, C, X (sandboxed, 60 s) and I (seeds 0–2) with outcome capture (TR-FR-003)."""
from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

from rattle_lab import sandbox

EXCERPT = 400
IN_DOCKER = Path("/.dockerenv").exists() or bool(os.environ.get("TWIN_SANDBOXED"))  # the artifact's container is the sandbox there: no systemd, and no network


def outcome_of(proc_rc, stdout: bytes, timed_out: bool) -> dict:
    """proc_rc as Python reports it for the program itself: negative = killed by that signal."""
    sig = -proc_rc if isinstance(proc_rc, int) and proc_rc < 0 else None
    return {"accepted": True, "stdout_sha256": hashlib.sha256(stdout).hexdigest(), "stdout_excerpt": stdout[:EXCERPT].decode("utf-8", "replace"),
            "status": None if (timed_out or sig) else proc_rc, "signal": sig, "timeout": timed_out}


def run_binary(binary: Path, stdin: bytes, timeout: float = 60, sandboxed: bool = True, mem_gib: float = 4) -> dict:
    binary = Path(binary).resolve()
    sandboxed = sandboxed and not IN_DOCKER
    if sandboxed:
        # bwrap reports a signal as 128+N, which a u8 exit status can also be: a waitpid inside the sandbox writes
        # the program's own status (negative = signal) to /work/status.
        scratch = Path(tempfile.mkdtemp(prefix="tr-exec-"))
        wrap = ("import subprocess, sys; r = subprocess.run(sys.argv[1:]); "
                "open('/work/status', 'w').write(str(r.returncode)); sys.exit(0)")
        argv = sandbox.build(["python3", "-I", "-c", wrap, str(binary)], scratch, mem_gib=mem_gib, ro=[binary.parent])
    else:
        argv, scratch = [str(binary)], Path(tempfile.mkdtemp(prefix="tr-exec-"))  # a program finds an empty folder
    try:
        p = subprocess.run(argv, input=stdin, capture_output=True, timeout=timeout, cwd=scratch)
        rc = p.returncode
        if sandboxed:
            st = scratch / "status"
            rc = int(st.read_text()) if st.exists() else rc
        return outcome_of(rc, p.stdout, False)
    except subprocess.TimeoutExpired as e:
        return outcome_of(None, e.stdout or b"", True)


def classify_interpreter(rc: int, stdout: bytes, stderr: bytes) -> str | None:
    """`ub` when the interpreter reports undefined behavior, `fault` for its own failures, else None."""
    err = stderr.decode("utf-8", "replace").lower()
    if "undefined behavior" in err or "undefined behaviour" in err or "\nub:" in err or err.startswith("ub:"):
        return "ub"
    if "fault" in err or "unsupported" in err or "limit" in err and rc not in (0,):
        return "fault"
    return None


def run_interpreter(rattle: Path, mir: Path, stdin: bytes, seed: int, timeout: float = 120, sandboxed: bool = True) -> dict:
    cmd = [str(Path(rattle).resolve()), "interpret", str(Path(mir).resolve()), "--seed", str(seed)]
    if sandboxed:
        scratch = Path(tempfile.mkdtemp(prefix="tr-int-"))
        argv = sandbox.build(cmd, scratch, mem_gib=8, ro=[Path(mir).resolve().parent])
    else:
        argv = cmd
    try:
        p = subprocess.run(argv, input=stdin, capture_output=True, timeout=timeout)
        o = outcome_of(p.returncode, p.stdout, False)
        o["kind"] = classify_interpreter(p.returncode, p.stdout, p.stderr)
        o["stderr_excerpt"] = p.stderr[:EXCERPT].decode("utf-8", "replace")
        return o
    except subprocess.TimeoutExpired as e:
        o = outcome_of(None, e.stdout or b"", True)
        o["kind"] = None
        return o
