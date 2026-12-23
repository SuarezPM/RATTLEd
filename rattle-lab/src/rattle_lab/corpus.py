"""Corpus: pin rattle-index entries (mirror + commit), generate Bazel wrappers, build matrix.

Everything fetched here is UNTRUSTED. Mirrors are bare (`git clone --mirror` runs no hooks); checkouts are
extracted with `git archive` (no hooks, no filters); builds run only through `lab run --trust untrusted`.
"""
import concurrent.futures as cf
import csv
import datetime as dt
import io
import json
import re
import subprocess
import tarfile
from collections import Counter
from pathlib import Path

from . import schema
from .paths import DATA, ROOT

CORPUS = DATA / "corpus"
RATTLE_DIR = ROOT / "rattle" / "rattle"
BAZEL = DATA / "toolchain" / "bin" / "bazel"  # pinned Bazel 9.3.1 (sha256 in toolchain/bazel-9.3.1.sha256); no bazelisk in the sandbox
REPO_CACHE = DATA / "toolchain" / "bazel-repo-cache"
DISK_CACHE = DATA / "toolchain" / "bazel-disk-cache"
# D-OR-18: one medium job gets 4 of the 12 hardware threads (3 medium tokens × 4 = 12) and a quarter of the RAM.
RESOURCES = "--local_resources=memory=HOST_RAM*.25 --local_resources=cpu=4 --jobs=4"
SAFE = re.compile(r"[^A-Za-z0-9._-]")


def manifest_path(version: str) -> Path:
    return CORPUS / f"manifest.{version}.jsonl"


def git(*args, cwd=None, timeout=900) -> subprocess.CompletedProcess:
    env = {"GIT_TERMINAL_PROMPT": "0", "PATH": "/usr/bin:/bin", "HOME": str(CORPUS), "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "protocol.file.allow=never", *args],
                          cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)


def slug(entry: dict) -> str:
    return SAFE.sub("_", entry["id"])


def mirror(entry: dict) -> tuple[str, str | None, str]:
    m = CORPUS / "mirrors" / f"{slug(entry)}.git"
    if not m.exists():
        r = git("clone", "--mirror", "--quiet", entry["repo"], str(m))
        if r.returncode != 0:
            return "upstream-gone", None, r.stderr.strip()[:200]
    else:
        git("remote", "update", "--prune", cwd=m)
    commit = (entry.get("build") or {}).get("commit")
    pinned_from = "index-commit"
    if commit and git("cat-file", "-e", f"{commit}^{{commit}}", cwd=m).returncode != 0:
        commit = None
    if not commit:
        r = git("rev-parse", "HEAD", cwd=m)
        if r.returncode != 0:
            return "upstream-gone", None, "empty repository"
        commit, pinned_from = r.stdout.strip(), "default-branch-head"
    return "ok", commit, pinned_from


def to_entry(e: dict, commit: str | None, pinned_from: str, version: str, status: str) -> dict:
    b = e.get("build") or {}
    system = {"bazel": "bazel", "antt": "antt-project", "rattle-cli": "other"}.get(b.get("system"), "none")
    c12 = (commit or "0" * 12)[:12]
    ce = {
        "id": f"ce:{SAFE.sub('_', e['id'])}@{c12}", "name": e["name"], "repo": e["repo"], "commit": commit or "0" * 40,
        "pinned_at": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "corpus_version": version,
        "ecosystem": e.get("ecosystem", "unknown"), "build_status": "upstream-gone" if status == "upstream-gone" else ("unknown" if system == "bazel" else "not-bazel"),
        "build": {"system": system, **({"module": b["module"]} if b.get("module") else {}), "targets": b.get("targets") or []},
        "index_audit": {"tier": (e.get("audit") or {}).get("tier"), **(e.get("audit") or {}), "index_id": e["id"], "kind": e.get("kind"), "category": e.get("category")},
        "build_run_ids": [],
    }
    if commit:
        ce["pinned_from"] = pinned_from
    return ce


def sync(index: Path, version: str, jobs: int = 6) -> list[dict]:
    data = json.loads(index.read_text())
    entries = [e for e in data["entries"] if e.get("repo", "").startswith("https://")]
    (CORPUS / "mirrors").mkdir(parents=True, exist_ok=True)
    out = {}
    with cf.ThreadPoolExecutor(jobs) as ex:
        futs = {ex.submit(mirror, e): e for e in entries}
        for fu in cf.as_completed(futs):
            e = futs[fu]
            try:
                status, commit, info = fu.result()
            except Exception as exc:  # timeout etc.
                status, commit, info = "upstream-gone", None, str(exc)[:200]
            out[e["id"]] = to_entry(e, commit, info if status == "ok" else "default-branch-head", version, status)
            print(f"[corpus] {e['id']}: {status} {commit or info}", flush=True)
    rows = [out[e["id"]] for e in entries]
    for r in rows:
        schema.validate("corpus-entry", r)
    manifest_path(version).write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    return rows


def load(version: str) -> list[dict]:
    return [json.loads(line) for line in manifest_path(version).read_text().splitlines() if line.strip()]


def save(version: str, rows: list[dict]) -> None:
    for r in rows:
        schema.validate("corpus-entry", r)
    manifest_path(version).write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def checkout(ce: dict) -> Path:
    """Extract the pinned tree with `git archive` into corpus/checkouts/<slug>@<c12> (read-only data)."""
    s = ce["id"][3:].replace("@", "@")
    dest = CORPUS / "checkouts" / SAFE.sub("_", s)
    if dest.exists():
        return dest
    m = CORPUS / "mirrors" / f"{ce['index_audit']['index_id'] and SAFE.sub('_', ce['index_audit']['index_id'])}.git"
    r = subprocess.run(["git", "--git-dir", str(m), "archive", "--format=tar", ce["commit"]], capture_output=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode()[:200])
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
        t.extractall(dest, filter="data")
    return dest


RULE_RX = re.compile(r"\b(rattle_binary|rattle_library|rattle_test|program_test)\s*\(\s*(?:[^()]|\([^()]*\))*?\bname\s*=\s*\"([^\"]+)\"", re.S)


def module_root(co: Path, module: str) -> tuple[Path, str]:
    """The folder holding the entry's MODULE.bazel (some repos keep it in a subfolder) and the module's real name."""
    cands = sorted(co.rglob("MODULE.bazel"), key=lambda p: len(p.parts))
    for m in cands:
        if "/.git/" in str(m):
            continue
        nm = re.search(r"module\(\s*name\s*=\s*\"([^\"]+)\"", m.read_text(errors="replace"))
        if nm and nm.group(1) == module:
            return m.parent, module
    if cands:
        nm = re.search(r"module\(\s*name\s*=\s*\"([^\"]+)\"", cands[0].read_text(errors="replace"))
        return cands[0].parent, (nm.group(1) if nm else module)
    return co, module


def discover_targets(root: Path) -> list[str]:
    out = []
    for b in sorted(list(root.rglob("BUILD.bazel")) + list(root.rglob("BUILD"))):
        if not b.is_file() or "/.git/" in str(b):
            continue
        pkg = str(b.parent.relative_to(root))
        for m in RULE_RX.finditer(b.read_text(errors="replace")):
            out.append(f"//{'' if pkg == '.' else pkg}:{m.group(2)}")
    return out


def valid_targets(root: Path, targets: list[str]) -> list[str]:
    ok = []
    for t in targets:
        if "..." in t or ":" not in t:
            continue
        pkg, name = t[2:].split(":", 1) if t.startswith("//") else ("", t)
        d = root / pkg
        build = d / "BUILD.bazel" if (d / "BUILD.bazel").exists() else d / "BUILD"
        if build.exists() and re.search(rf"name\s*=\s*\"{re.escape(name)}\"", build.read_text(errors="replace")):
            ok.append(t)
    return ok


def wrapper(ce: dict) -> Path:
    co = checkout(ce)
    module = ce["build"].get("module") or ce["name"]
    co, module = module_root(co, module)
    ce["build"]["module"] = module
    w = CORPUS / "wrappers" / SAFE.sub("_", ce["id"][3:])
    w.mkdir(parents=True, exist_ok=True)
    bv = (co / ".bazelversion").read_text().strip() if (co / ".bazelversion").exists() else (RATTLE_DIR / ".bazelversion").read_text().strip()
    (w / ".bazelversion").write_text(bv + "\n")
    (w / ".bazelrc").write_text("build --incompatible_strict_action_env\n"
                                "build --sandbox_default_allow_network=false\nbuild --keep_going\n")
    (w / "MODULE.bazel").write_text(f'''# Generated by lab corpus wrapper for {ce["id"]} (untrusted checkout, read-only).
module(name = "lab_wrapper")

bazel_dep(name = "rattle")
local_path_override(module_name = "rattle", path = "{RATTLE_DIR}")

bazel_dep(name = "{module}")
local_path_override(module_name = "{module}", path = "{co}")
''')
    targets = valid_targets(co, ce["build"].get("targets") or []) or discover_targets(co)[:8]
    ce["build"]["targets"] = targets
    aliases = []
    for i, t in enumerate(targets):
        name = SAFE.sub("_", t.split(":")[-1] if ":" in t else t.rsplit("/", 1)[-1]) or f"t{i}"
        aliases.append(f'alias(name = "{name}_{i}", actual = "@{module}{t if t.startswith("//") else "//" + t}")')
    (w / "BUILD.bazel").write_text("\n".join(aliases) + "\n")
    ce["build"]["wrapper_path"] = str(w)
    return w


def classify(exit_code, log_text: str, ce: dict) -> str:
    if exit_code == "timeout":
        return "timeout"
    if exit_code == "oom":
        return "oom"
    if isinstance(exit_code, int) and exit_code == 0:
        pf = (ce.get("index_audit") or {}).get("proved_false_targets") or []
        if pf and set(pf) >= set(ce["build"].get("targets") or []):
            return "built-unproved"
        return "proved"
    if re.search(r"(Error downloading|Failed to fetch|Unable to fetch|Unknown host|java\.net\.UnknownHostException|failed to download)", log_text):
        return "fetch-required"
    if re.search(r"(module|bazel_dep).*(version|incompatible)|requires Bazel", log_text):
        return "toolchain-mismatch"
    return "refused"


def matrix(rows: list[dict]) -> tuple[str, list[list]]:
    tiers = sorted({(r.get("index_audit") or {}).get("tier") or "none" for r in rows})
    statuses = sorted({r["build_status"] for r in rows})
    cnt = Counter(((r.get("index_audit") or {}).get("tier") or "none", r["build_status"]) for r in rows)
    table = [["tier", *statuses, "total"]]
    for t in tiers:
        row = [cnt[(t, s)] for s in statuses]
        table.append([t, *row, sum(row)])
    tot = [sum(cnt[(t, s)] for t in tiers) for s in statuses]
    table.append(["total", *tot, sum(tot)])
    md = "| " + " | ".join(map(str, table[0])) + " |\n|" + "---|" * len(table[0]) + "\n"
    md += "".join("| " + " | ".join(map(str, r)) + " |\n" for r in table[1:])
    return md, table


def write_matrix(version: str) -> str:
    rows = load(version)
    md, table = matrix(rows)
    (CORPUS / f"matrix.{version}.md").write_text(f"# Corpus build matrix {version} (n = {len(rows)})\n\n" + md)
    with open(CORPUS / f"matrix.{version}.csv", "w", newline="") as fh:
        csv.writer(fh).writerows(table)
    return md


def sandbox_bazel(sub: str, w: Path, flags: str, targets: str, log: str) -> list[str]:
    """argv for one Bazel invocation inside the sandbox (output base in /work, server shut down at the end)."""
    b = f"{BAZEL} --output_user_root=/work/.bazel --host_jvm_args=-Xmx3g --max_idle_secs=60"
    # the output root is removed at the end: corpus builds would otherwise keep ~1 GB each (D-OR-13)
    return ["bash", "-c", f"{b} {sub} {flags} {targets} > /work/{log} 2>&1; rc=$?; {b} shutdown >/dev/null 2>&1; "
            "chmod -R u+w /work/.bazel 2>/dev/null; rm -rf /work/.bazel; exit $rc"]
