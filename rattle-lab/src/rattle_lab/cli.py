"""`lab` command line."""
import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

from . import artifact, claims, corpus, dedupe, doctor, draft, finding, gates, ledger, paper, run, toolchain
from .paths import DATA, ROOT


def _run_args(p):
    p.add_argument("--project", required=True, choices=["OR", "PB", "TR", "RL"])
    p.add_argument("--task", required=True)
    p.add_argument("--kind", required=True)
    p.add_argument("--lane", default="light", choices=["heavy", "medium", "light"])
    p.add_argument("--trust", default="trusted", choices=["trusted", "untrusted"])
    p.add_argument("--mem-gib", type=float)
    p.add_argument("--seed", type=int)
    p.add_argument("--input", action="append")
    p.add_argument("--output", action="append")
    p.add_argument("--cwd")
    p.add_argument("--timeout", type=float)
    p.add_argument("--net", action="store_true")
    p.add_argument("--ro", action="append", help="extra read-only bind (sandbox)")
    p.add_argument("--rw", action="append", help="extra read-write bind (sandbox)")
    p.add_argument("--scratch", help="sandbox scratch dir, bound at /work")
    p.add_argument("--sandbox-cwd", help="cwd inside the sandbox (default /work)")
    p.add_argument("--verdict", choices=["proved", "refused", "built-unproved", "error", "n/a"])
    p.add_argument("--verdict-from-exit", action="store_true")
    p.add_argument("--metric", action="append", help="k=v")
    p.add_argument("--metric-file", help="k=v lines the command writes during the run; merged into metrics afterwards")
    p.add_argument("--notes")
    p.add_argument("--detach", action="store_true")
    p.add_argument("--log")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("argv", nargs=argparse.REMAINDER)


def _lab_run(argv: list[str], **kw) -> int:
    """Run a nested `lab run` with the given options (used by smoke, corpus build, ...)."""
    cmd = [sys.argv[0], "run"]
    for k, v in kw.items():
        flag = "--" + k.replace("_", "-")
        if v is True:
            cmd.append(flag)
        elif isinstance(v, list):
            for x in v:
                cmd += [flag, str(x)]
        elif v is not None:
            cmd += [flag, str(v)]
    return subprocess.run([*cmd, "--", *argv]).returncode


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lab", description="Rattle research program lab tooling")
    sub = ap.add_subparsers(dest="cmd", required=True)

    _run_args(sub.add_parser("run", help="run a command with provenance"))

    lg = sub.add_parser("ledger").add_subparsers(dest="sub", required=True)
    v = lg.add_parser("verify")
    v.add_argument("--dir")
    v.add_argument("--rehash", action="store_true")
    lg.add_parser("reindex")
    t = lg.add_parser("tail")
    t.add_argument("project")
    t.add_argument("-n", type=int, default=5)

    d = sub.add_parser("doctor")
    d.add_argument("--strict", action="store_true")

    tc = sub.add_parser("toolchain").add_subparsers(dest="sub", required=True)
    b = tc.add_parser("bootstrap")
    b.add_argument("--resume", action="store_true")
    b.add_argument("--given")
    b.add_argument("--dry-run", action="store_true")
    b.add_argument("--detach", action="store_true")
    tc.add_parser("hashes")
    ch = tc.add_parser("compare-hash")
    ch.add_argument("--community-prefix", required=True)
    ch.add_argument("--community-suffix", required=True)
    sm = tc.add_parser("smoke")
    sm.add_argument("--only")

    fd = sub.add_parser("finding").add_subparsers(dest="sub", required=True)
    n = fd.add_parser("new")
    n.add_argument("--project", required=True)
    n.add_argument("--title", required=True)
    n.add_argument("--class", dest="cls", required=True)
    n.add_argument("--severity", required=True)
    n.add_argument("--run", action="append")
    s = fd.add_parser("show")
    s.add_argument("id")
    ls = fd.add_parser("list")
    ls.add_argument("--project")
    tr = fd.add_parser("transition")
    tr.add_argument("id")
    tr.add_argument("to")
    tr.add_argument("--by", default="agent")
    tr.add_argument("--note", default="")
    dd = fd.add_parser("dedupe")
    dd.add_argument("id")
    dd.add_argument("--keywords", nargs="+", required=True)
    dd.add_argument("--no-gh", action="store_true")
    dr = fd.add_parser("draft")
    dr.add_argument("id")
    sy = fd.add_parser("sync")
    sy.add_argument("--dry-run", action="store_true")
    sy.add_argument("--mock", help="JSON file {url: {state, comments}} instead of gh")
    st = fd.add_parser("set")
    st.add_argument("id")
    st.add_argument("json", help="JSON object merged into the finding")

    co = sub.add_parser("corpus").add_subparsers(dest="sub", required=True)
    cs = co.add_parser("sync")
    cs.add_argument("--index", required=True)
    cs.add_argument("--version", default="v1")
    cs.add_argument("--jobs", type=int, default=6)
    cw = co.add_parser("wrappers")
    cw.add_argument("--version", default="v1")
    cw.add_argument("--only")
    cb = co.add_parser("build")
    cb.add_argument("--version", default="v1")
    cb.add_argument("--tier", default="end-to-end,partial")
    cb.add_argument("--lane", default="medium")
    cb.add_argument("--only")
    cb.add_argument("--timeout", type=float, default=3600)
    cb.add_argument("--retry", action="store_true", help="also rebuild entries with a final status")
    sd = co.add_parser("set-derived")
    sd.add_argument("--version", default="v1")
    sd.add_argument("--file", required=True, help="JSONL of {id, derived_audit}")
    st = co.add_parser("set-in-tr")
    st.add_argument("--version", default="v1")
    st.add_argument("--file", required=True, help="JSONL of {id, in_tr}")
    cf_ = co.add_parser("fetch")
    cf_.add_argument("--version", default="v1")
    cf_.add_argument("--only")
    cm = co.add_parser("matrix")
    cm.add_argument("--version", default="v1")

    gt = sub.add_parser("gate").add_subparsers(dest="sub", required=True)
    for name in ("check", "require"):
        g = gt.add_parser(name)
        g.add_argument("gate", choices=list(gates.GATES))
        g.add_argument("--record", action="store_true")
    sub.add_parser("status")

    pp = sub.add_parser("paper").add_subparsers(dest="sub", required=True)
    pi = pp.add_parser("init")
    pi.add_argument("project", choices=["PB", "TR", "RL"])
    pi.add_argument("--repo", required=True)

    cl = sub.add_parser("claims").add_subparsers(dest="sub", required=True)
    cll = cl.add_parser("lint")
    cll.add_argument("paths", nargs="+")
    clv = cl.add_parser("verify")
    clv.add_argument("--repo", required=True)

    ar = sub.add_parser("artifact").add_subparsers(dest="sub", required=True)
    apk = ar.add_parser("pack")
    apk.add_argument("project", choices=["OR", "PB", "TR", "RL"])
    apk.add_argument("--repo")
    apk.add_argument("--out")

    a = ap.parse_args(argv)
    return dispatch(a)


def dispatch(a) -> int:
    if a.cmd == "run":
        return run.command(a)
    if a.cmd == "ledger":
        if a.sub == "verify":
            probs = ledger.verify(Path(a.dir) if a.dir else None, rehash=a.rehash)
            for p in probs:
                print(p)
            print(f"ledger verify: {'OK' if not probs else f'{len(probs)} problems'}")
            return 1 if probs else 0
        if a.sub == "reindex":
            print(f"indexed {ledger.reindex()} runs")
            return 0
        if a.sub == "tail":
            for _, _, line in list(ledger.records(a.project))[-a.n:]:
                r = json.loads(line)
                print(r["run_id"], r["task_id"], r["kind"], r["exit_code"], r["wall_s"])
            return 0
    if a.cmd == "doctor":
        return doctor.command(a)
    if a.cmd == "toolchain":
        if a.sub == "bootstrap":
            argv = toolchain.bootstrap_argv(a.resume, a.given)
            argv[0] = sys.argv[0]
            if a.dry_run:
                argv.insert(2, "--dry-run")
            if a.detach:
                argv.insert(2, "--detach")
            print(shlex.join(argv)) if a.dry_run else None
            return subprocess.run(argv).returncode
        if a.sub == "hashes":
            print(json.dumps(toolchain.hashes(), indent=2))
            return 0
        if a.sub == "compare-hash":
            res = toolchain.compare(a.community_prefix, a.community_suffix)
            h = toolchain.hashes().get("rattle_sha256", "")
            print(f"compare-hash: {res} (local {h[:8]}…{h[-4:]} vs community {a.community_prefix}…{a.community_suffix})")
            return _lab_run(["true"], project="OR", task="OR-T015", kind="toolchain.compare-hash", lane="light",
                            metric=[f"match={res}", f"community={a.community_prefix}...{a.community_suffix}"])
        if a.sub == "smoke":
            rc = 0
            for kind, cwd, argv in toolchain.SMOKE:
                if a.only and a.only not in kind:
                    continue
                rc |= _lab_run(argv, project="OR", task="OR-T016", kind=kind, lane="medium", cwd=cwd, timeout=3600) != 0
            return rc
    if a.cmd == "finding":
        return finding_cmd(a)
    if a.cmd == "corpus":
        return corpus_cmd(a)
    if a.cmd == "gate":
        rs = gates.check(a.gate)
        print(f"{a.gate}: {'PASS' if not rs else 'FAIL'}")
        for r in rs:
            print(f"  - {r}")
        if a.record:
            _lab_run(["true"], project="OR", task="OR-T028", kind=f"gate.{a.gate.lower()}", lane="light",
                     metric=[f"pass={'true' if not rs else 'false'}"], notes="; ".join(rs)[:500] or None)
        if a.sub == "require" and rs:
            return 4
        return 0 if not rs else 1
    if a.cmd == "status":
        print(gates.status(), end="")
        return 0
    if a.cmd == "paper":
        for p in paper.init(a.project, Path(a.repo)):
            print(f"created {p}")
        return 0
    if a.cmd == "claims":
        probs = claims.lint([Path(p) for p in a.paths]) if a.sub == "lint" else claims.verify(Path(a.repo))
        for p in probs:
            print(p)
        print(f"claims {a.sub}: {'OK' if not probs else f'{len(probs)} problems'}")
        return 1 if probs else 0
    if a.cmd == "artifact":
        print(artifact.pack(a.project, Path(a.repo) if a.repo else None, Path(a.out) if a.out else None))
        return 0
    return 2


def finding_cmd(a) -> int:
    try:
        if a.sub == "new":
            f = finding.new(a.project, a.title, a.cls, a.severity, a.run)
            print(f["finding_id"])
        elif a.sub == "show":
            print(json.dumps(finding.load(a.id), indent=2, ensure_ascii=False))
        elif a.sub == "list":
            for f in finding.all_findings():
                if not a.project or f["project"] == a.project:
                    print(f"{f['finding_id']}  {f['state']:<12} {f['severity']} {f['class']:<12} {f['title'][:70]}")
        elif a.sub == "transition":
            f = finding.transition(a.id, a.to, a.by, a.note)
            print(f"{f['finding_id']} -> {f['state']}")
        elif a.sub == "set":
            f = finding.load(a.id)
            f.update(json.loads(a.json))
            finding.save(f)
        elif a.sub == "dedupe":
            f = finding.load(a.id)
            f["dedupe"] = dedupe.dedupe(a.keywords, run_gh=not a.no_gh)
            finding.save(f)
            print(json.dumps(f["dedupe"], indent=2))
        elif a.sub == "draft":
            print(draft.write(finding.load(a.id)))
        elif a.sub == "sync":
            return sync_findings(a)
    except finding.GuardError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 3
    return 0


def sync_findings(a) -> int:
    mock = json.loads(Path(a.mock).read_text()) if a.mock else None
    for f in finding.all_findings():
        if f["state"] not in ("filed", "acknowledged"):
            continue
        for t in f.get("targets", []):
            if not t.get("url"):
                continue
            if mock is not None:
                info = mock.get(t["url"])
            else:
                r = subprocess.run(["gh", "issue", "view", t["url"], "--json", "state,stateReason,comments"], capture_output=True, text=True)
                info = json.loads(r.stdout) if r.returncode == 0 else None
            if not info:
                continue
            reason = (info.get("stateReason") or "").upper()
            to = None
            if info.get("state", "").upper() == "CLOSED":
                to = {"NOT_PLANNED": "wontfix", "DUPLICATE": "duplicate"}.get(reason, "fixed")
                if f["state"] == "filed" and to == "fixed":
                    to = "acknowledged"  # must pass through acknowledged first
            elif info.get("comments") and f["state"] == "filed":
                to = "acknowledged"
            if to:
                print(f"{f['finding_id']}: {f['state']} -> {to}{' (dry-run)' if a.dry_run else ''}")
                if not a.dry_run:
                    finding.transition(f["finding_id"], to, "lab-sync", f"gh {t['url']}")
    return 0


def corpus_cmd(a) -> int:
    if a.sub == "sync":
        rows = corpus.sync(Path(a.index), a.version, a.jobs)
        print(f"manifest.{a.version}: {len(rows)} entries")
        return 0
    if a.sub == "matrix":
        print(corpus.write_matrix(a.version), end="")
        return 0
    rows = corpus.load(a.version)
    if a.sub == "wrappers":
        made = 0
        for ce in rows:
            if ce["build"]["system"] != "bazel" or ce["build_status"] == "upstream-gone" or (a.only and a.only not in ce["id"]):
                continue
            try:
                corpus.wrapper(ce)
                made += 1
            except Exception as e:
                print(f"[wrapper] {ce['id']}: {e}")
        corpus.save(a.version, rows)
        print(f"wrappers: {made}")
        return 0
    if a.sub == "set-derived":
        by = {}
        for line in Path(a.file).read_text().splitlines():
            if line.strip():
                d = json.loads(line)
                by[d["id"]] = d["derived_audit"]
        n = 0
        for ce in rows:
            if ce["id"] in by:
                ce["derived_audit"] = by[ce["id"]]
                n += 1
        corpus.save(a.version, rows)
        print(f"derived_audit set on {n} entries")
        return 0
    if a.sub == "set-in-tr":
        by = {d["id"]: d["in_tr"] for d in map(json.loads, filter(str.strip, Path(a.file).read_text().splitlines()))}
        for ce in rows:
            if ce["id"] in by:
                ce["in_tr"] = by[ce["id"]]
        corpus.save(a.version, rows)
        print(f"in_tr set on {sum(ce['id'] in by for ce in rows)} entries, true on {sum(bool(ce.get('in_tr')) for ce in rows)}")
        return 0
    if a.sub == "fetch":
        bad = 0
        for ce in rows:
            if ce["build"]["system"] != "bazel" or ce["build_status"] == "upstream-gone" or (a.only and a.only not in ce["id"]):
                continue
            w = Path(ce["build"].get("wrapper_path") or corpus.wrapper(ce))
            scratch = DATA / "scratch" / "fetch" / w.name
            scratch.mkdir(parents=True, exist_ok=True)
            cmd = corpus.sandbox_bazel("fetch", w, f"--repository_cache={corpus.REPO_CACHE}", "//...", "fetch.log")
            rc = _lab_run(cmd, project="OR", task="OR-T024", kind="fetch.bazel", lane="light", net=True, mem_gib=15, timeout=1800,
                          scratch=str(scratch), sandbox_cwd=str(w), ro=[str(corpus.checkout(ce)), str(corpus.BAZEL.parent)],
                          rw=[str(w), str(corpus.REPO_CACHE)], input=[f"kind=corpus-entry,uri={ce['repo']},commit={ce['commit']},trust=untrusted"], notes=ce["id"])
            # the wrapper is bound rw so the fetch writes MODULE.bazel.lock, which offline builds need
            bad += rc != 0
            print(f"[corpus fetch] {ce['id']}: rc={rc}", flush=True)
        print(f"fetch failures: {bad}")
        return 0
    if a.sub == "build":
        tiers = set(a.tier.split(","))
        for ce in rows:
            tier = (ce.get("index_audit") or {}).get("tier")
            if ce["build"]["system"] != "bazel" or ce["build_status"] in ("upstream-gone",) or tier not in tiers:
                continue
            if a.only and a.only not in ce["id"]:
                continue
            if ce["build_status"] != "unknown" and not a.retry:
                continue
            w = Path(ce["build"].get("wrapper_path") or corpus.wrapper(ce))
            targets = [f"//:{line.split(chr(34))[1]}" for line in (w / "BUILD.bazel").read_text().splitlines() if line.startswith("alias")]
            scratch = DATA / "scratch" / "corpus" / w.name
            scratch.mkdir(parents=True, exist_ok=True)
            log = scratch / "build.log"
            # No --nofetch: repository rules re-run offline against the shared, read-only repository cache.
            # The trusted disk cache (filled by the smoke runs) is read-only here (--noremote_upload_local_results).
            flags = (f"--repository_cache={corpus.REPO_CACHE} --repo_contents_cache= --disk_cache={corpus.DISK_CACHE} --noremote_upload_local_results "
                     "--spawn_strategy=local " + corpus.RESOURCES)
            cmd = corpus.sandbox_bazel("build", w, flags, " ".join(shlex.quote(t) for t in targets), "build.log")
            before = {r["run_id"] for r in ledger.find(lambda r: r["kind"] == "corpus.build", "OR")}
            _lab_run(cmd, project="OR", task="OR-T025", kind="corpus.build", lane=a.lane, trust="untrusted", mem_gib=15,
                     timeout=a.timeout, scratch=str(scratch), sandbox_cwd=str(w), ro=[str(w), str(corpus.checkout(ce)), str(corpus.REPO_CACHE), str(corpus.DISK_CACHE), str(corpus.BAZEL.parent)], input=[f"kind=corpus-entry,uri={ce['repo']},commit={ce['commit']},trust=untrusted"],
                     output=[str(log)], notes=ce["id"])
            new = [r for r in ledger.find(lambda r: r["kind"] == "corpus.build", "OR") if r["run_id"] not in before]
            rec = new[-1] if new else None
            text = log.read_text(errors="replace") if log.exists() else ""
            ce["build_status"] = corpus.classify(rec["exit_code"] if rec else 1, text, ce)
            if rec:
                ce["build_run_ids"].append(rec["run_id"])
            corpus.save(a.version, rows)
            print(f"[corpus build] {ce['id']}: {ce['build_status']}", flush=True)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
