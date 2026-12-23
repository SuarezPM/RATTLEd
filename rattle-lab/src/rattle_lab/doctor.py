"""`lab doctor`: host and toolchain readiness table."""
import json
import os
import platform
import shutil
import subprocess

from .paths import DATA, hashes_file
from .toolchain import ARTIFACTS


def checks() -> list[tuple[str, bool, str]]:
    out = []
    cpu = open("/proc/cpuinfo").read()
    out.append(("avx2", " avx2" in cpu, "required"))
    mem_gib = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    out.append(("ram>=32GiB", mem_gib >= 32, f"{mem_gib:.0f} GiB"))
    free = shutil.disk_usage(DATA).free / 1e9
    out.append(("disk>=40G", free >= 40, f"{free:.0f} GB free"))
    major, minor = (int(x) for x in platform.release().split(".")[:2])
    out.append(("kernel>=6.7", (major, minor) >= (6, 7), platform.release()))
    for tool in ("bwrap", "systemd-run", "bazel", "uv", "gcc", "rustup", "jq", "git"):
        out.append((tool, shutil.which(tool) is not None, shutil.which(tool) or "missing"))
    lake = shutil.which("lake") or os.path.expanduser("~/.elan/bin/lake")
    out.append(("lake/elan", os.path.exists(lake), lake))
    scope = subprocess.run(["systemd-run", "--user", "--scope", "--quiet", "-p", "MemoryMax=1G", "--", "true"], capture_output=True).returncode == 0
    out.append(("user-scopes", scope, "systemd --user scope"))
    for key, path in ARTIFACTS.items():
        out.append((key.replace("_sha256", ""), path.is_file(), str(path)))
    h = json.loads(hashes_file().read_text()) if hashes_file().exists() else {}
    out.append(("hashes.json", all(h.get(k) for k in ARTIFACTS), str(hashes_file())))
    return out


def command(a) -> int:
    rows = checks()
    w = max(len(r[0]) for r in rows)
    for name, ok, detail in rows:
        print(f"{'OK ' if ok else 'NO '} {name.ljust(w)}  {detail}")
    bad = [r for r in rows if not r[1]]
    return 1 if (a.strict and bad) else 0
