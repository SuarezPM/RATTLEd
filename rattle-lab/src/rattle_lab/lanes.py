"""Lanes: heavy = exclusive flock (excludes medium); medium = shared heavy flock + 2-token semaphore; light = free."""
import fcntl
import os
import time
from contextlib import contextmanager
from pathlib import Path

from .paths import DATA

MEDIUM_TOKENS = 3  # D-OR-17: 46 GiB host, admission control guards memory
MIN_AVAILABLE_GIB = {"heavy": 20, "medium": 12, "light": 0}
MAX_PSI_SOME_AVG60 = 10.0  # % of time some task stalled on memory (D-OR-15)


def memory_ok(lane: str) -> tuple[bool, str]:
    """Admission control after the 2026-12-20 host freeze: no medium/heavy job starts under memory pressure."""
    need = MIN_AVAILABLE_GIB.get(lane, 0)
    if not need:
        return True, ""
    avail = 0.0
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            avail = int(line.split()[1]) / 2**20
    psi = 0.0
    try:
        first = open("/proc/pressure/memory").readline().split()
        psi = float(first[2].split("=")[1])
    except OSError:
        pass
    if avail < need or psi > MAX_PSI_SOME_AVG60:
        return False, f"MemAvailable {avail:.1f} GiB (need {need}), PSI some avg60 {psi:.1f}%"
    return True, ""


@contextmanager
def hold(lane: str, locks: Path | None = None, poll_s: float = 0.5):
    locks = locks or DATA / "locks"
    locks.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    fds = []
    while True:
        ok, why = memory_ok(lane)
        if ok:
            break
        print(f"[lab] {lane} lane waiting: {why}", flush=True)
        time.sleep(60)
    try:
        if lane in ("heavy", "medium"):
            fd = os.open(locks / "heavy.lock", os.O_RDWR | os.O_CREAT, 0o644)
            fds.append(fd)
            fcntl.flock(fd, fcntl.LOCK_EX if lane == "heavy" else fcntl.LOCK_SH)
        if lane == "medium":
            got = None
            while got is None:
                for i in range(MEDIUM_TOKENS):
                    fd = os.open(locks / f"medium.{i}.lock", os.O_RDWR | os.O_CREAT, 0o644)
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        got = fd
                        break
                    except BlockingIOError:
                        os.close(fd)
                if got is None:
                    time.sleep(poll_s)
            fds.append(got)
        elif lane != "light" and lane not in ("heavy",):
            raise ValueError(f"unknown lane {lane}")
        yield time.monotonic() - t0
    finally:
        for fd in reversed(fds):
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)
