"""Write a calibration patch with `diff -u` from a host and a list of exact text edits (never hand-written hunks).
Usage from Python: mkpatch(case_id, host, [(relpath, old, new), ...]); each `old` must occur exactly once."""
import shutil
import subprocess
import tempfile
from pathlib import Path

CAL = Path(__file__).resolve().parent


def mkpatch(case_id: str, host: str, edits: list[tuple[str, str, str]]) -> str:
    with tempfile.TemporaryDirectory() as t:
        a, b = Path(t) / "a", Path(t) / "b"
        shutil.copytree(CAL / "hosts" / host, a)
        shutil.copytree(CAL / "hosts" / host, b)
        for rel, old, new in edits:
            f = b / rel
            s = f.read_text()
            if s.count(old) != 1:
                raise ValueError(f"{case_id}: {rel}: the text to replace occurs {s.count(old)} times")
            f.write_text(s.replace(old, new))
        r = subprocess.run(["diff", "-ru", "a", "b"], cwd=t, capture_output=True, text=True)
    lines = []
    for l in r.stdout.splitlines():
        if l.startswith("diff "):
            continue
        if l.startswith("--- ") or l.startswith("+++ "):
            l = l.split("\t")[0]
        lines.append(l)
    patch = "\n".join(lines) + "\n"
    (CAL / "patches" / f"{case_id}.patch").write_text(patch)
    return patch
