"""`lab run`: execute one command with full provenance and append its RunRecord."""
import datetime as dt
import json
import os
import resource
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from . import lanes, ledger, sandbox, schema, ulid
from .paths import DATA, ROOT, hashes_file

ENV_ALLOW = ["PATH", "ANTT_CACHE_DIR", "JOBS", "JOB_MEMORY", "WORK", "SEED", "LC_ALL", "MAX_TYPE_DEPTH",
             "SKIPPED", "UNCOMPILED", "RUN_UNDER", "KERNEL", "NATIVE"]
PENDING = "0" * 64  # rattle_sha256 before the bootstrap produced a compiler (decision D-OR-02)


class TreeRss:
    """Samples the summed RSS of every descendant of this process (a whole process tree's peak memory)."""

    def __init__(self, interval: float = 2.0):
        import threading
        self.interval, self.peak_kib, self._stop = interval, 0, threading.Event()
        self._t = threading.Thread(target=self._loop, daemon=True)

    def _sample(self) -> int:
        kids, total = {}, 0
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            try:
                with open(f"/proc/{d}/stat") as fh:
                    ppid = int(fh.read().rsplit(")", 1)[1].split()[1])
                kids.setdefault(ppid, []).append(int(d))
            except (OSError, ValueError, IndexError):
                pass
        todo, seen = [os.getpid()], set()
        while todo:
            p = todo.pop()
            for c in kids.get(p, []):
                if c not in seen:
                    seen.add(c)
                    todo.append(c)
                    try:
                        with open(f"/proc/{c}/status") as fh:
                            total += next(int(l.split()[1]) for l in fh if l.startswith("VmRSS:"))
                    except (OSError, StopIteration, ValueError):
                        pass
        return total

    def _loop(self):
        while not self._stop.is_set():
            self.peak_kib = max(self.peak_kib, self._sample())
            self._stop.wait(self.interval)

    def start(self):
        self._t.start()

    def stop(self):
        self._stop.set()
        self._t.join(timeout=5)
        self.peak_kib = max(self.peak_kib, 0)


def now_iso() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def rattle_commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT / "rattle"), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "3237c1496"


def toolchain() -> dict:
    tc = {"rattle_commit": rattle_commit(), "rattle_sha256": PENDING}
    f = hashes_file()
    if f.exists():
        h = json.loads(f.read_text())
        for k in ("rattle_sha256", "antt_sha256", "antt_core_sha256", "bazel_version", "x86_run_sha256"):
            if h.get(k):
                tc[k] = h[k]
    return tc


def parse_input(spec: str, default_trust: str) -> dict:
    d = dict(kv.split("=", 1) for kv in spec.split(","))
    d.setdefault("kind", "file")
    d.setdefault("trust", default_trust)
    p = d.get("path")
    if p and Path(p).is_file():
        d["sha256"] = ledger.sha256_file(Path(p))
    return d


def describe_outputs(paths: list[str]) -> list[dict]:
    out = []
    for p in paths:
        path = Path(p)
        if path.is_file():
            out.append({"path": str(path.resolve()), "sha256": ledger.sha256_file(path), "bytes": path.stat().st_size})
    return out


def build_record(a, argv: list[str], cwd: str, sbx: dict) -> dict:
    rec = {
        "run_id": ulid.new(), "project": a.project, "task_id": a.task, "kind": a.kind,
        "started_at": now_iso(), "ended_at": now_iso(), "wall_s": 0.0,
        "argv": argv, "cwd": cwd, "lane": a.lane, "sandbox": sbx, "toolchain": toolchain(),
        "inputs": [parse_input(s, a.trust) for s in (a.input or [])],
        "env": {k: os.environ[k] for k in ENV_ALLOW if k in os.environ},
        "exit_code": 0, "outputs": [], "verdict": a.verdict or "n/a",
    }
    if a.seed is not None:
        rec["seed"] = a.seed
    if a.notes:
        rec["notes"] = a.notes
    if a.metric:
        rec["metrics"] = {k: _num(v) for k, v in (m.split("=", 1) for m in a.metric)}
    if a.trust == "untrusted" and not rec["inputs"]:
        rec["inputs"].append({"kind": "generated", "trust": "untrusted", "uri": "argv"})
    return rec


def measured_metrics(path) -> dict:
    """k=v lines that the command wrote to its metric file (--metric-file); missing file → none."""
    p = Path(path)
    if not p.is_file():
        return {}
    return {k.strip(): _num(v.strip()) for k, v in (l.split("=", 1) for l in p.read_text().splitlines() if "=" in l)}


def _num(v: str):
    for t in (int, float):
        try:
            return t(v)
        except ValueError:
            pass
    return {"true": True, "false": False}.get(v, v)


def command(a) -> int:
    argv = list(a.argv)
    if argv and argv[0] == "--":
        argv = argv[1:]
    if not argv:
        raise SystemExit("lab run: missing command after --")
    if a.net and not a.kind.startswith("fetch."):
        raise SystemExit("lab run: --net is allowed only with --kind fetch.*")
    cwd = str(Path(a.cwd).resolve()) if a.cwd else os.getcwd()
    untrusted = a.trust == "untrusted" or a.net
    mem = a.mem_gib or 15
    if untrusted:
        scratch = Path(a.scratch).resolve() if a.scratch else Path(tempfile.mkdtemp(prefix="sbx-", dir=DATA / "scratch" if (DATA / "scratch").exists() else None))
        scratch.mkdir(parents=True, exist_ok=True)
        full = sandbox.build(argv, scratch, mem_gib=mem, net=a.net, ro=[Path(p).resolve() for p in (a.ro or [])],
                             rw=[Path(p).resolve() for p in (a.rw or [])], chdir=a.sandbox_cwd or "/work")
        sbx = {"profile": sandbox.profile_name(mem, a.net), "mem_gib": mem, "net": bool(a.net)}
    elif a.mem_gib:
        full = sandbox.scope(argv, mem)
        sbx = {"profile": "none", "mem_gib": mem, "net": True}
    else:
        full = argv
        sbx = {"profile": "none", "net": True}
    rec = build_record(a, argv, cwd, sbx)
    if errs := schema.errors("run-record", rec):  # now, and not when the record of a finished run is appended
        raise SystemExit("lab run: the record would be refused: " + "; ".join(errs[:5]))
    if full[0] == "systemd-run":
        full.insert(1, f"--unit={_unit(rec)}")
    if a.dry_run:
        print(json.dumps({"exec": full, "record": rec}, indent=2, ensure_ascii=False))
        return 0
    if a.detach:
        log = Path(a.log or DATA / "logs" / f"{rec['run_id']}.log")
        log.parent.mkdir(parents=True, exist_ok=True)
        import sys
        child = [sys.argv[0], *[x for x in sys.argv[1:] if x != "--detach"]]
        env = os.environ
        with open(log, "ab") as fh:
            p = subprocess.Popen(child, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, env=env)
        print(json.dumps({"detached_pid": p.pid, "log": str(log)}))
        return 0
    with lanes.hold(a.lane) as waited:
        rec["lane_wait_s"] = round(waited, 3)
        rec["started_at"] = now_iso()
        t0 = time.monotonic()
        os.environ["LAB_RUN_ID"] = rec["run_id"]  # children cite the RunRecord that produced their output
        sampler = TreeRss()
        sampler.start()
        try:
            rc = _execute(full, cwd, a.timeout)
        finally:
            sampler.stop()
        rec["wall_s"] = round(time.monotonic() - t0, 3)
        rec.setdefault("metrics", {})
        rec["metrics"] = {**(rec["metrics"] or {}), "tree_rss_peak_kib": sampler.peak_kib}
        if getattr(a, "metric_file", None):
            rec["metrics"].update(measured_metrics(a.metric_file))
        rec["ended_at"] = now_iso()
    rec["max_rss_kib"] = int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    if rc == "timeout":
        rec["exit_code"] = "timeout"
    elif full[0] == "systemd-run" and _was_oom(_unit(rec)):
        rec["exit_code"] = "oom"
    elif rc < 0 or full[0] == "systemd-run" and rc in (137, 143):
        rec["exit_code"] = f"signal:{-rc if rc < 0 else rc - 128}"
    else:
        rec["exit_code"] = rc
    if rec["verdict"] == "n/a" and a.verdict_from_exit:
        rec["verdict"] = "proved" if rc == 0 else "refused"
    rec["outputs"] = describe_outputs(a.output or [])
    ledger.append(rec)
    print(f"[lab] run {rec['run_id']} exit={rec['exit_code']} wall={rec['wall_s']}s", flush=True)
    code = rec["exit_code"]
    return code if isinstance(code, int) and 0 <= code < 256 else 125


def _unit(rec: dict) -> str:
    return f"lab-{rec['run_id']}.scope"


def _was_oom(unit: str) -> bool:
    """Whether the kernel killed something in the scope for its memory. A failed scope stays until it is reset."""
    r = subprocess.run(["systemctl", "--user", "show", unit, "-p", "Result", "--value"], capture_output=True, text=True).stdout.strip()
    subprocess.run(["systemctl", "--user", "reset-failed", unit], capture_output=True)
    return r == "oom-kill"


def _execute(argv, cwd, timeout):
    try:
        p = subprocess.Popen(argv, cwd=cwd, start_new_session=True)
        try:
            return p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            return "timeout"
    except FileNotFoundError as e:
        print(f"[lab] {e}")
        return 127
