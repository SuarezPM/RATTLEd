"""PB-T026 baselines (RQ7): SpecGuard, rattle-assure and rattle-audit over the calibration set.

Each tool is untrusted community code: it runs only inside `lab run --trust untrusted` (no network, read-only
checkout and cases), through its documented CLI and JSON output, one sandbox per tool for all cases. A case counts
as detected when a finding of severity at or above the tool's warning level lies on a line that the case's patch
added or changed (±2 lines, for findings anchored on the signature). On a control (an unmodified host) any such
finding anywhere is a false positive.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from rattle_lab import corpus as labcorpus
from rattle_lab.paths import DATA, ROOT

from .calib import BUILD, CAL, key

TOOLS = {
    # name: (checkout id prefix, sys.path entry inside the checkout, import + call, argv template, low severities)
    "specguard": ("ozayyyy-specguard", "src", "from rattle_contract_linter.cli import main",
                  ["--format", "json", "--fail-on", "never", "{case}"], {"info", "note", "hint"}),
    "rattle-assure": ("euansmith2-rattle-assure", ".", "from rattle_assure.cli import main",
                      ["--format", "json", "--fail-on", "never", "{case}"], {"info", "low"}),
    "rattle-audit": ("dhruvildarji-rattle-audit", ".", "from rattle_audit.__main__ import main",
                     ["--json", "--all", "{case}"], {"info", "note"}),
}

DRIVER = r"""
import contextlib, inspect, io, json, os, sys, traceback
src, call, argv, cases, out = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), json.loads(sys.argv[4]), sys.argv[5]
sys.path.insert(0, src)
exec(call)
def call_main(args):
    try:
        takes = bool(inspect.signature(main).parameters)
    except (TypeError, ValueError):
        takes = False
    if takes:
        return main(args)
    sys.argv = ["tool"] + args
    return main()
for c in cases:
    buf, err = io.StringIO(), io.StringIO()
    rc = None
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            rc = call_main([a.replace("{case}", c["dir"]) for a in argv])
    except SystemExit as e:
        rc = e.code
    except Exception:
        err.write(traceback.format_exc())
        rc = "exception"
    with open(os.path.join(out, c["id"] + ".json"), "w") as fh:
        json.dump({"rc": rc, "stdout": buf.getvalue(), "stderr": err.getvalue()[-2000:]}, fh)
"""


def checkout(prefix: str) -> Path:
    hits = sorted((DATA / "corpus" / "checkouts").glob(prefix + "_*"))
    if not hits:
        raise FileNotFoundError(prefix)
    return hits[0]


def changed_lines(patch: str) -> dict[str, set[int]]:
    """{file: new-side line numbers that the patch adds}."""
    out, f, n = {}, None, 0
    for l in patch.splitlines():
        if l.startswith("+++ b/"):
            f = l[6:]
            out.setdefault(f, set())
        elif l.startswith("@@"):
            n = int(re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", l).group(1))
        elif f is not None and not l.startswith("---"):
            if l.startswith("+"):
                out[f].add(n)
                n += 1
            elif l.startswith(" "):
                n += 1
    return out


def findings(doc) -> list[dict]:
    """Every dict in a tool's JSON that names a line, with its file and severity when it says them."""
    res = []

    def walk(x, path=None):
        if isinstance(x, dict):
            p = x.get("file") or x.get("path") or x.get("uri") or path
            line = x.get("line") or x.get("startLine") or x.get("start_line") or x.get("line_start")
            sev = x.get("severity") or x.get("level")
            rule = x.get("rule") or x.get("rule_id") or x.get("ruleId") or x.get("id") or x.get("check") or x.get("code")
            if isinstance(line, int) and (sev is not None or rule is not None):
                res.append({"file": str(p) if p else None, "line": line, "severity": str(sev).lower() if sev else None,
                            "rule": str(rule) if rule else None})
            for v in x.values():
                walk(v, p if isinstance(p, str) else path)
        elif isinstance(x, list):
            for v in x:
                walk(v, path)
    walk(doc)
    return res


def run_tool(name: str, cases: list[dict], work: Path) -> Path:
    prefix, sub, call, argv, _ = TOOLS[name]
    co = checkout(prefix)
    out = work / name
    out.mkdir(parents=True, exist_ok=True)
    cmd = ["uv", "run", "--project", str(ROOT / "workspaces/rattle-lab"), "lab", "run", "--project", "PB", "--task", "PB-T026",
           "--kind", f"pb.baseline.{name}", "--lane", "light", "--trust", "untrusted", "--mem-gib", "4", "--timeout", "1800",
           "--scratch", str(work), "--rw", str(out), "--ro", str(co), "--ro", str(BUILD),
           "--input", f"kind=repo,uri=corpus:{co.name},trust=untrusted",
           "--", "python3", "-I", "-c", DRIVER, str(co / sub), call, json.dumps(argv), json.dumps(cases), str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    (work / f"{name}.lab.txt").write_text(r.stdout[-4000:] + r.stderr[-4000:])
    return out


def score(name: str, out: Path, k: list[dict]) -> dict:
    low = TOOLS[name][4]
    rows = []
    for c in k:
        p = out / (c["case_id"] + ".json")
        raw = json.loads(p.read_text()) if p.exists() else {"rc": "missing", "stdout": ""}
        try:
            doc = json.loads(raw["stdout"]) if raw["stdout"].strip() else None
        except json.JSONDecodeError:
            doc = None
        fs = [f for f in findings(doc) if f["severity"] not in low] if doc is not None else []
        if c["class"] == "control":
            hit = bool(fs)
        else:
            ch = changed_lines((CAL / c["patch_path"]).read_text())
            hit = any(f["file"] and any(f["file"].endswith(cf) and any(abs(f["line"] - n) <= 2 for n in ns)
                                        for cf, ns in ch.items()) for f in fs)
        rows.append({"case_id": c["case_id"], "class": c["class"], "parsed": doc is not None, "rc": raw["rc"],
                     "findings": len(fs), "detected": hit, "rules": sorted({f["rule"] for f in fs if f["rule"]})[:12],
                     "stderr": raw.get("stderr", "")[-300:] if doc is None else ""})
    return {"tool": name, "cases": rows}


def run(out_json: Path) -> dict:
    k = key()
    cases = [{"id": c["case_id"], "dir": str(BUILD / c["case_id"])} for c in k]
    work = DATA / "scratch" / "pb-baselines"
    res = {}
    for name in TOOLS:
        try:
            out = run_tool(name, cases, work)
            s = score(name, out, k)
            parsed = sum(r["parsed"] for r in s["cases"])
            s["status"] = "ran" if parsed else "not-runnable"
            if not parsed:
                s["reason"] = "no case produced parseable JSON: " + next((r["stderr"] for r in s["cases"] if r["stderr"]), "")[:300]
        except Exception as e:  # recorded, not fatal
            s = {"tool": name, "status": "not-runnable", "reason": repr(e)[:300], "cases": []}
        res[name] = s
    out_json.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    return res
