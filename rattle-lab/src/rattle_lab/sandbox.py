"""Untrusted-run sandbox: systemd-run user scope (cgroup memory cap) + bwrap (no network, ro toolchain)."""
from pathlib import Path

from .paths import ROOT

RO_TRY = ["/etc/alternatives", "/etc/ssl", "/etc/ca-certificates", "/etc/resolv.conf", "/etc/passwd", "/etc/group",
          "/etc/ld.so.cache", "/etc/localtime", "/etc/nsswitch.conf", "/etc/hosts"]


def profile_name(mem_gib: float, net: bool) -> str:
    if net:
        return "bwrap+net-fetch"
    return {15: "bwrap+mem15", 32: "bwrap+mem32", 36: "bwrap+mem36"}.get(int(mem_gib), "bwrap+mem15")


def scope(argv: list[str], mem_gib: float) -> list[str]:
    return ["systemd-run", "--user", "--scope", "--quiet", "-p", f"MemoryMax={mem_gib:g}G", "-p", "MemorySwapMax=0", "--", *argv]


def build(argv: list[str], scratch: Path, mem_gib: float = 15, net: bool = False, ro: list[Path] = (),
          rw: list[Path] = (), toolchain: Path | None = None, env: dict | None = None, chdir: str = "/work") -> list[str]:
    toolchain = toolchain or ROOT / "rattle"
    bw = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session"]
    if net:
        bw.append("--share-net")
    bw += ["--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/bin", "/sbin",
           "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib", "/lib64"]
    for p in RO_TRY:
        bw += ["--ro-bind-try", p, p]
    bw += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    # Toolchain at its real path so absolute paths in Bazel modules keep working, plus /opt/rattle alias.
    bw += ["--ro-bind", str(toolchain), str(toolchain), "--ro-bind", str(toolchain), "/opt/rattle"]
    for p in ro:
        bw += ["--ro-bind", str(p), str(p)]
    for p in rw:
        bw += ["--bind", str(p), str(p)]
    bw += ["--bind", str(scratch), "/work", "--chdir", chdir, "--clearenv",
           "--setenv", "HOME", "/work", "--setenv", "PATH", "/opt/rattle/rattle/build:/usr/bin",
           "--setenv", "ANTT_CACHE_DIR", "/work/.antt-cache", "--setenv", "LC_ALL", "C"]
    for k, v in (env or {}).items():
        bw += ["--setenv", k, v]
    bw += ["--", *argv]
    return scope(bw, mem_gib)
