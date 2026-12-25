"""In-sandbox probe session (D-PB-12): one warm Bazel server per crate, and the ⊥-probe of all its functions in batch.

Runs INSIDE `lab run --trust untrusted` with the system python3 and only the standard library, so the Bazel server
stays alive between the `.dev` runs. The batch inserts the probe into every eligible function, reads which goals stay
open, answers them all at once per strategy, and attributes each refusal to its answer by its line in proofs/Lib.antt.
Anything it cannot attribute goes to the one-function-at-a-time path (`probe.probe_one`), in the same session.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from . import devout, probe, rtscan



class Session:
    def __init__(self, job: dict):
        self.job = job
        self.runs = 0

    def dev(self, only: str | None = None) -> dict:
        j = self.job
        cmd = [*j["bazel"], "run", *j["flags"], j["label"] + ".dev"] + (["--", "--only", only] if only else [])
        try:
            p = subprocess.run(cmd, cwd=j["cwd"], capture_output=True, text=True, timeout=j.get("timeout", 1200))
            out = p.stdout + p.stderr
        except subprocess.TimeoutExpired:
            out = "error: pbw session: .dev timed out\n"
        self.runs += 1
        self.last = out
        with open(Path(j["work"]) / "dev.log", "a") as fh:
            fh.write(f"\n===== run {self.runs} only={only}\n{out}")
        return devout.parse(out)

    def build(self) -> int:
        j = self.job
        p = subprocess.run([*j["bazel"], "build", *j["flags"], j["label"]], cwd=j["cwd"], capture_output=True, text=True,
                           timeout=j.get("timeout", 1200))
        self.runs += 1
        with open(Path(j["work"]) / "dev.log", "a") as fh:
            fh.write(f"\n===== build {self.runs}\n{p.stdout}{p.stderr}")
        return p.returncode

    def test(self, label: str, all_output: bool = False) -> tuple[int, str]:
        """`bazel test` of a witness target: 0 tests pass, 3 a test failed, anything else the build failed."""
        j = self.job
        p = subprocess.run([*j["bazel"], "test", *j["flags"], label, "--test_output=" + ("all" if all_output else "errors")], cwd=j["cwd"], capture_output=True,
                           text=True, timeout=j.get("timeout", 1200))
        self.runs += 1
        with open(Path(j["work"]) / "dev.log", "a") as fh:
            fh.write(f"\n===== test {self.runs} {label}\n{p.stdout}{p.stderr}")
        return p.returncode, p.stdout + p.stderr

    def shutdown(self):
        subprocess.run([*self.job["bazel"], "shutdown"], cwd=self.job["cwd"], capture_output=True)


def test_modules(crate_dir: Path) -> set:
    """Names of modules declared under `#[cfg(test)]` anywhere in the crate."""
    import re
    names = set()
    for f in probe.sources(crate_dir)[1]:
        names |= set(re.findall(r"#\[cfg\(test\)\]\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)", f.read_text()))
    return names


def needs_function(record: str | None) -> str | None:
    """`needs.base64-symbol-needs` → `base64-symbol`."""
    if not record:
        return None
    r = record.split(".")[-1]
    return r[: -len("-needs")] if r.endswith("-needs") else None


def spans_of(texts, bases, pending: dict) -> dict:
    """{fn: [(file, first, last), …]} (1-based lines) of each answer that compose_answers wrote. `texts` and `bases`
    are {proofs/ path: text}, or proofs/Lib.antt's text alone."""
    if isinstance(texts, str):
        texts, bases = {probe.LIB: texts}, {probe.LIB: bases}
    spans = {}
    for fn, a in pending.items():
        if a[0] == "record":
            rel = a[3] if len(a) > 3 else probe.LIB
            L, B = texts[rel].split("\n"), set(bases.get(rel, "").split("\n"))
            marker = f"record {{ {a[2][0]} = λ known. absurd ("
            spans[fn] = [(rel, i + 1, i + 1) for i, l in enumerate(L) if marker in l and l not in B]
        else:
            L = texts[probe.LIB].split("\n")
            spans[fn] = []
            for g in a[1]:
                head = f"pub {fn}-{g} "
                k = next(i + 1 for i, l in enumerate(L) if l.startswith(head))
                spans[fn].append((probe.LIB, k, k + 1))
    return spans


def attribute(r: dict, spans: dict) -> tuple[set, bool]:
    """Which functions' answers failed; and whether some error could not be attributed (ambiguous run)."""
    failed, ambiguous = set(), False
    for e in r["errors"]:
        f = e.get("function")
        if e["file"] and "proofs/" in e["file"] and e["line"]:
            rel = "proofs/" + e["file"].split("proofs/")[-1]
            hit = [fn for fn, ss in spans.items() if any(fr == rel and a <= e["line"] <= b for fr, a, b in ss)]
            if len(hit) == 1:
                failed.add(hit[0])
                continue
        if f in spans:
            failed.add(f)
            continue
        ambiguous = True
    if not r["passed"] and not r["errors"]:
        ambiguous = True
    return failed, ambiguous


BATCH = 60  # `.dev` prints 100 errors at most, and a function that it doesn't name would have to go alone


def probe_crate(job: dict) -> dict:
    """Batch first; every batch candidate is then re-proved alone, because in a batch a caller sees its callees'
    probes as facts (`ensures pbw_probe : ⊥`) and could close its own probe with a callee's unproved one."""
    s = Session(job)
    crate_dir, root = Path(job["crate_dir"]), Path(job["root"])
    bases = probe.read_proofs(crate_dir)
    obs, items = [], {}
    tests = test_modules(crate_dir)
    base, files = probe.sources(crate_dir)
    for f in files:
        for it in rtscan.scan_text(f.read_text(), str(f.relative_to(root))):
            g = probe.goal_name(crate_dir, f, it)
            row = {"file": str(f.relative_to(root)), "fn": it.item_path, "goal": g, "line": it.line_start}
            ok, why = probe.eligible(it)
            parts = set(f.relative_to(base).with_suffix("").parts) | set(it.item_path.split("::")[:-1])
            if ok and ("#[test]" in it.attrs or parts & tests):
                ok, why = False, "test-code"  # `.dev` checks no tests (they belong to NAME.tests.dev)
            if job.get("goals") is not None and g not in job["goals"]:
                continue
            if not ok:
                obs.append({**row, "status": "ineligible", "reason": why})
            elif g in items:
                obs.append({**row, "status": "ineligible", "reason": "duplicate-goal-name"})
            else:
                items[g] = (f, it, row)
    result = {"obs": obs, "candidates": {}, "mode": "batch"}
    base = s.dev()
    if not base["passed"]:
        if not base["errors"]:  # nothing from the checker: Bazel itself failed (lock, stale output base, OOM)
            refused = {"status": "error", "errors": ["infrastructure: " + s.last.strip()[-300:]]}
        else:
            refused = {"status": "baseline-refused", "errors": [e["message"][:160] for e in base["errors"][:3]]}
        obs += [{**row, **refused} for _, _, row in items.values()]
        result["runs"] = s.runs
        s.shutdown()
        return result
    originals = {f: f.read_text() for f, _, _ in items.values()}

    def insert(goals):
        for f in originals:
            text = originals[f]
            its = sorted((items[g][1] for g in goals if items[g][0] == f), key=lambda it: it.line_start, reverse=True)
            for it in its:
                text = probe.apply(text, probe.plan(text, it))
            f.write_text(text)

    def restore():
        for f, t in originals.items():
            f.write_text(t)
        probe.restore_proofs(crate_dir, bases)

    done, alone, names = {}, set(), sorted(items)
    for part in (names[k:k + BATCH] for k in range(0, len(names), BATCH)):
        if len(names) == 1:
            alone = set(names)
            break
        insert(part)
        r0 = s.dev()
        ambiguous = any(not e.get("function") and not any(probe.is_probe_goal(x) for x in e["missing_fields"]) for e in r0["errors"])
        reported = {g["function"] for g in r0["open_goals"]} | {needs_function(e["record"]) for e in r0["errors"] if e["record"]}
        if reported - set(part):
            ambiguous = True
        pending = {}
        for g in part:
            a = probe.pending_answer(r0, g)
            if a is None:
                alone.add(g)  # closed in the batch, maybe by a callee's probe: re-prove alone
            else:
                pending[g] = a
        if ambiguous:
            alone |= set(part)
            pending = {}
        tried = {g: [] for g in pending}
        for strat in probe.STRATEGIES:
            if not pending:
                break
            texts = probe.compose_answers(bases, pending, job["crate"], strat)
            insert(pending)  # a function that closed would be reported again, and lends its ⊥ to its callers
            probe.write_proofs(crate_dir, texts, bases)
            r = s.dev()
            failed, amb = attribute(r, spans_of(texts, bases, pending))
            odd = {e.get("function") for e in r["errors"] if not probe.reached_tactic([e["message"]])}  # no tactic saw it
            for g in odd & set(pending):
                alone.add(g)
                del pending[g]
            amb |= bool(odd - alone)
            if amb:
                alone |= set(pending)
                pending = {}
                break
            for g in list(pending):
                tried[g].append(strat)
                if g not in failed:
                    alone.add(g)  # closed with an answer: re-prove alone too
                    del pending[g]
        for g in pending:
            done[g] = {"status": "open", "tried": tried[g]}
        restore()
    if len(names) > 1:
        result["mode"] = f"batch(alone={len(alone)})"
    for g in sorted(alone):
        f, it, row = items[g]
        r = probe.probe_one(s.dev, crate_dir, f, it, job["crate"])
        done[g] = {k: v for k, v in r.items() if k != "patch"}
        restore()
    for g, (f, it, row) in items.items():
        obs.append({**row, **done[g]})
        if done[g]["status"] == "certified-candidate":
            result["candidates"][g] = done[g]
    # leave the crate as the confirmation build needs it: the probe and answer of every candidate, nothing else
    cands = result["candidates"]
    insert(cands)
    ans = {g: d["answer"] for g, d in cands.items() if d["strategy"] != "default"}
    if ans:
        probe.write_proofs(crate_dir, probe.compose_answers(bases, ans, job["crate"], {g: cands[g]["strategy"] for g in ans}), bases)
    result["runs"] = s.runs
    s.shutdown()
    return result


def mutants(job: dict) -> dict:
    """PB-FR-007: each mutant changes one function body; `.dev --only` on that function. A mutant whose function still
    passes `survived` (the contract cannot tell the change apart), otherwise `killed`. Files are restored each time."""
    s = Session(job)
    base = s.dev()
    if not base["passed"]:
        s.shutdown()
        return {"baseline": "refused" if base["errors"] else "error", "rows": [], "runs": s.runs}
    witness = job.get("witness")  # PB-T030: the crate's own tests, unproved, run on each surviving mutant
    tests_ok = None
    if witness:
        rc, _ = s.test(witness)
        tests_ok = rc == 0
    rows = []
    for m in job["mutants"]:
        f = Path(m["file"])
        orig = f.read_text()
        f.write_text(orig[:m["start"]] + m["replacement"] + orig[m["end"]:])
        try:
            r = s.dev(m["goal"])
            status = "survived" if r["passed"] else "killed" if devout.judged(r) else "not-judged" if r["errors"] else "error"
            row = {"mutant_id": m["mutant_id"], "status": status, "errors": [e["message"][:120] for e in r["errors"][:2]]}
            if status == "survived" and tests_ok:
                rc, out = s.test(witness)
                row["tests"] = {0: "pass", 3: "fail"}.get(rc, f"build-error-{rc}")
                if rc == 3:
                    row["witness"] = [l.strip()[:200] for l in out.splitlines() if "FAIL" in l or "panicked" in l or "assert" in l][:6]
        finally:
            f.write_text(orig)
        rows.append(row)
    s.shutdown()
    return {"baseline": "passed", "tests_baseline": tests_ok, "rows": rows, "runs": s.runs}


def variants(job: dict) -> dict:
    """Calibration design: apply each variant's exact text edits to the crate, run `.dev`, restore. One warm session."""
    s = Session(job)
    crate = Path(job["crate_dir"])
    rows = []
    for v in job["variants"]:
        saved = {}
        ok = True
        for rel, old, new in v["edits"]:
            f = crate / rel
            saved.setdefault(f, f.read_text())
            t = f.read_text()
            if t.count(old) != 1:
                ok = False
                rows.append({"id": v["id"], "ships": False, "errors": [f"edit does not apply once in {rel} ({t.count(old)} times)"]})
                break
            f.write_text(t.replace(old, new))
        if ok and v.get("check") == "build":  # e.g. proved = False: no `.dev` target; does the release build succeed?
            rc = s.build()
            rows.append({"id": v["id"], "ships": rc == 0, "errors": [] if rc == 0 else [f"bazel build exit {rc}"], "open": []})
        elif ok:
            r = s.dev()
            rows.append({"id": v["id"], "ships": r["passed"],
                         "errors": [f"{e['file']}:{e['line']}: {e['message'][:200]}" for e in r["errors"][:3]],
                         "open": [f"{g['function']}/{g['name']}" for g in r["open_goals"][:5]]})
        for f, t in saved.items():
            f.write_text(t)
    s.shutdown()
    return {"rows": rows, "runs": s.runs}


def main(path: str) -> int:
    job = json.loads(Path(path).read_text())
    mode = job.get("mode")
    if mode in ("refusals", "serve"):
        from . import refusals
        s = Session(job)
        out = (refusals.run_job if mode == "refusals" else refusals.serve)(job, s)
        s.shutdown()
        Path(job["work"], "session.json").write_text(json.dumps(out, ensure_ascii=False))
        return 0
    out = mutants(job) if mode == "mutants" else variants(job) if mode == "variants" else probe_crate(job)
    Path(job["work"], "session.json").write_text(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
