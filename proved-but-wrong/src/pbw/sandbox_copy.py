"""Sandbox copies (PB-FR-013/014): copy a crate into a scratch Bazel module, edit only the copy, run Bazel inside
`lab run --trust untrusted` (no network, pinned Bazel, read-only repo/disk caches), capture the diff."""
from __future__ import annotations

import difflib
import os
import shutil
import subprocess
from pathlib import Path

from rattle_lab import corpus as labcorpus
from rattle_lab.paths import DATA, ROOT

RATTLE = ROOT / "rattle" / "rattle"


def make(src: Path, work: Path, name: str = "host") -> Path:
    """work/mod: a root module whose only package is a copy of `src` (BUILD labels rewritten to @rattle)."""
    mod = work / "mod"
    if mod.exists():
        shutil.rmtree(mod)
    shutil.copytree(src, mod, symlinks=False)
    for b in list(mod.rglob("BUILD.bazel")) + list(mod.rglob("BUILD")):
        t = b.read_text()
        t = t.replace('load("//bazel:', 'load("@rattle//bazel:').replace('load("//tests:', 'load("@rattle//tests:').replace('"//library/', '"@rattle//library/')
        b.write_text(t)
    (mod / "MODULE.bazel").write_text(f'module(name = "{name}")\n\nbazel_dep(name = "rattle")\nlocal_path_override(module_name = "rattle", path = "{RATTLE}")\n')
    (mod / ".bazelversion").write_text((RATTLE / ".bazelversion").read_text())
    (mod / ".bazelrc").write_text("build --incompatible_strict_action_env\nbuild --sandbox_default_allow_network=false\n")
    lock = DATA / "toolchain" / "host-module.lock"
    if lock.exists():
        shutil.copyfile(lock, mod / "MODULE.bazel.lock")
    return mod


def diff(orig: Path, mod: Path) -> str:
    out = []
    for f in sorted(mod.rglob("*")):
        if not f.is_file() or f.name in ("MODULE.bazel", ".bazelversion", ".bazelrc", "MODULE.bazel.lock") or "bazel-" in str(f.relative_to(mod)):
            continue
        rel = f.relative_to(mod)
        a = (orig / rel).read_text(errors="replace").splitlines(True) if (orig / rel).exists() else []
        b = f.read_text(errors="replace").splitlines(True)
        out += difflib.unified_diff(a, b, f"a/{rel}", f"b/{rel}")
    return "".join(out)


def bazel(mod: Path, sub: str, targets: list[str], *, project: str, task: str, kind: str, log: str, extra: str = "",
          timeout: float = 1200, fresh_cache: bool = False, net: bool = False, post: str = "") -> tuple[int, str]:
    """Run one Bazel command in `mod` inside the sandbox; returns (lab exit code, log text)."""
    work = mod.parent
    flags = (f"--repository_cache={labcorpus.REPO_CACHE} --repo_contents_cache= " +
             # D-PB-15: even a fresh confirmation reads the trusted shared disk cache (read-only); the crate's own
             # actions miss it anyway, and re-proving the whole library per confirmation takes hours (and crashed once).
             f"--disk_cache={labcorpus.DISK_CACHE} --noremote_upload_local_results " +
             "--spawn_strategy=local " + labcorpus.RESOURCES + " " + extra)
    root = "$OB" if fresh_cache else "/work/.bazel"
    b = f"{labcorpus.BAZEL} --output_user_root={root} --host_jvm_args=-Xmx3g --max_idle_secs=60"
    env = "ANTT_CACHE_DIR=$(mktemp -d /work/antt.XXXX) " if fresh_cache else ""
    pre = "OB=$(mktemp -d /work/ob.XXXX); " if fresh_cache else ""
    script = f"{pre}cd {mod} && {env}{b} {sub} {flags} {' '.join(targets)} > /work/{log} 2>&1; rc=$?; {post + "; " if post else ""}{b} shutdown >/dev/null 2>&1; exit $rc"
    cmd = ["uv", "run", "--project", str(ROOT / "workspaces/rattle-lab"), "lab", "run", "--project", project, "--task", task, "--kind", kind,
           "--lane", "medium", "--trust", "untrusted", "--mem-gib", os.environ.get("PBW_MEM", "15"), "--timeout", str(timeout), "--scratch", str(work),
           "--rw", str(work), "--ro", str(labcorpus.REPO_CACHE), "--ro", str(labcorpus.DISK_CACHE), "--ro", str(labcorpus.BAZEL.parent)]
    if net:
        cmd = [c for c in cmd if c not in ("--trust", "untrusted")] + ["--net"]
        cmd[cmd.index("--kind") + 1] = "fetch." + kind.split(".", 1)[-1]
        cmd += ["--rw", str(labcorpus.REPO_CACHE)]
    cmd += ["--", "bash", "-c", script]
    r = subprocess.run(cmd, capture_output=True, text=True)
    text = (work / log).read_text(errors="replace") if (work / log).exists() else r.stdout + r.stderr
    return r.returncode, text


def make_entry(ce: dict, work: Path) -> tuple[Path, Path]:
    """Copy an entry's pinned checkout to work/src and its wrapper to work/wrap (local_path_override → work/src).
    Returns (wrap, module_root_in_src); edits go to the copy only."""
    co = labcorpus.checkout(ce)
    root, _ = labcorpus.module_root(co, ce["build"].get("module") or ce["name"])
    src = work / "src"
    wrap = work / "wrap"
    for d in (src, wrap):
        if d.exists():
            shutil.rmtree(d)
    shutil.copytree(co, src, symlinks=True)
    shutil.copytree(Path(ce["build"]["wrapper_path"]), wrap)
    new_root = src / root.relative_to(co)
    m = wrap / "MODULE.bazel"
    m.write_text(m.read_text().replace(f'path = "{root}"', f'path = "{new_root}"'))
    return wrap, new_root


def wrapper_targets(wrap: Path) -> list[str]:
    import re
    return [f"//:{n}" for n in re.findall(r'alias\(name = "([^"]+)"', (wrap / "BUILD.bazel").read_text())]


def session(job: dict, *, project: str, task: str, timeout: float = 4 * 3600) -> dict:
    """Run `pbw.session` inside ONE sandbox so the Bazel server stays warm across the crate's `.dev` runs (D-PB-12).
    The disk cache is a reflink (copy-on-write) copy of the shared one, writable but private to this work dir, so an
    untrusted build can never write into the cache that other builds read (D-PB-13)."""
    import json

    work = Path(job["work"])
    stale = work / ".bazel"  # a previous, interrupted session's output base can keep Bazel from starting
    if stale.exists():
        subprocess.run(["chmod", "-R", "u+w", str(stale)])
        subprocess.run(["rm", "-rf", str(stale)])
    (work / "dev.log").unlink(missing_ok=True)
    cache = work / "disk-cache"
    if not cache.exists():
        subprocess.run(["cp", "-a", "--reflink=auto", str(labcorpus.DISK_CACHE), str(cache)], check=True)
    job = {**job, "bazel": [str(labcorpus.BAZEL), "--output_user_root=/work/.bazel", "--host_jvm_args=-Xmx3g", "--max_idle_secs=900"],
           "flags": [f"--repository_cache={labcorpus.REPO_CACHE}", "--repo_contents_cache=", f"--disk_cache={cache}",
                     "--spawn_strategy=local", *labcorpus.RESOURCES.split()]}
    (work / "job.json").write_text(json.dumps(job))
    (work / "session.json").unlink(missing_ok=True)
    src = Path(__file__).resolve().parents[1]
    boot = f"import sys; sys.path.insert(0, {str(src)!r}); from pbw.session import main; sys.exit(main({str(work / 'job.json')!r}))"
    cmd = ["uv", "run", "--project", str(ROOT / "workspaces/rattle-lab"), "lab", "run", "--project", project, "--task", task,
           "--kind", "pb.probe.session", "--metric", f"crate={job.get('entry') or job['crate']}", "--lane", "medium", "--trust", "untrusted", "--mem-gib", os.environ.get("PBW_MEM", "15"), "--timeout", str(timeout),
           "--scratch", str(work), "--rw", str(work), "--ro", str(labcorpus.REPO_CACHE), "--ro", str(labcorpus.BAZEL.parent),
           "--ro", str(src), "--", "python3", "-I", "-c", boot]
    r = subprocess.run(cmd, capture_output=True, text=True)
    for d in (work / ".bazel", cache):  # disk budget: a session's output base and private cache are not reused
        if d.exists():
            subprocess.run(["chmod", "-R", "u+w", str(d)])
            subprocess.run(["rm", "-rf", str(d)])
    out = work / "session.json"
    if not out.exists():
        raise RuntimeError(f"session failed (lab exit {r.returncode}): {(r.stdout + r.stderr)[-600:]}")
    return json.loads(out.read_text())
