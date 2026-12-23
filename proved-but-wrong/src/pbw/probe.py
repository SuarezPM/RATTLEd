"""⊥-probe (PB-FR-004/005): add `ensures pbw_probe { ⊥ }` to a function and see whether it can be proved.

If an extra `⊥` postcondition is provable, the function's other facts are contradictory (vacuous contract,
unreachable body, or an unsatisfiable `requires`). Insertion is purely textual and keeps indentation.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

from . import rtscan

PROBE_NAME = "pbw_probe"


@dataclass
class Plan:
    item_path: str
    line: int          # 1-based line after which the probe is inserted
    text: str          # the inserted line


def eligible(it: rtscan.FnItem) -> tuple[bool, str]:
    if it.is_main or it.name == "main":
        return False, "main"
    if "async" in it.qualifiers:
        return False, "async"
    if it.in_trait:
        return False, "trait-method"
    if it.name.startswith("closure@"):
        return False, "closure"
    if it.body is None:
        return False, "no-body"
    if not it.clauses and not it.marks:
        return False, "no-clauses-or-marks"
    if any(c.kind == "always" or c.name == "io" for c in it.clauses):
        return False, "io-clauses"  # an extra plain ensures changes the shape of the io answers (D-PB-10)
    return True, ""


def plan(src: str, it: rtscan.FnItem) -> Plan:
    lines = src.splitlines()
    if it.clauses:
        last = max(c.line_end for c in it.clauses)
        ref = lines[it.clauses[-1].line_start - 1]
    else:
        # after the signature: the line before the body's `{` (or the `{` line itself if inline)
        last = it.body[0] - 1 if lines[it.body[0] - 1].strip() == "{" else it.body[0] - 1
        ref = lines[max(0, it.line_start - 1)]
        if not lines[it.body[0] - 1].strip().startswith("{"):
            # `fn f() -> u8 {` on one line: insert before the brace by splitting the line
            last = it.body[0]
    indent = re.match(r"\s*", ref).group(0) if it.clauses else re.match(r"\s*", lines[it.line_start - 1]).group(0) + "    "
    return Plan(it.item_path, last, f"{indent}ensures {PROBE_NAME} {{ ⊥ }}")


def apply(src: str, p: Plan) -> str:
    lines = src.splitlines(keepends=True)
    target = lines[p.line - 1] if p.line - 1 < len(lines) else ""
    stripped = target.rstrip("\n")
    if stripped.rstrip().endswith("{") and not stripped.strip() == "{" and p.line - 1 < len(lines) and "ensures" not in stripped and "requires" not in stripped:
        # signature and body brace on one line: move the brace to its own line after the probe
        head = stripped.rstrip()[:-1].rstrip()
        indent = re.match(r"\s*", stripped).group(0)
        lines[p.line - 1] = f"{head}\n{p.text}\n{indent}{{\n"
        return "".join(lines)
    lines.insert(p.line, p.text + "\n")
    return "".join(lines)


def diff(a: str, b: str, name: str) -> str:
    return "".join(difflib.unified_diff(a.splitlines(keepends=True), b.splitlines(keepends=True), f"a/{name}", f"b/{name}", n=1))


def escalate(obs: dict, d25_unsat: bool, findings_root=None, tr_inbox=None):
    """Escalation rule (spec US2.AS2): a certified probe on a #[total] function whose `requires` D25 cannot
    show unsatisfiable means a total function proved ⊥ from satisfiable facts: a candidate S1 (false verdict)."""
    from pathlib import Path

    from rattle_lab import finding

    r = obs["result"]
    if r.get("status") != "certified" or not r.get("total_marked") or d25_unsat:
        return None
    f = finding.new("PB", f"⊥ provable for #[total] {obs['target'].get('item_path')} in {obs['entry']} with satisfiable requires",
                    "PB-K1-escalated", "S1", obs.get("run_ids", []), root=findings_root)
    r["escalated"] = True
    inbox = Path(tr_inbox) if tr_inbox else Path(__file__).resolve().parents[3] / "twinrattle" / "inbox.md"
    if inbox.parent.exists():
        with open(inbox, "a") as fh:
            fh.write(f"- {f['finding_id']} from PB: certified ⊥-probe on total function {obs['target'].get('item_path')} ({obs['entry']}); check front-end/MIR.\n")
    return f


STRATEGIES = ["omega", "grind", "grind_qf"]
GOAL = f"returns-clause-{PROBE_NAME}"


PROBE_GOAL = re.compile(rf"^returns(?:-.+)?-clause-{PROBE_NAME}$")


def is_probe_goal(name: str) -> bool:
    """A function with early returns has one probe goal per exit: `returns-then-len-eq0-clause-pbw_probe`, …"""
    return bool(PROBE_GOAL.match(name or ""))


def answer_text(fn_path: str, crate: str, strategy: str, goal: str = GOAL, levels: bool = True) -> str:
    n = fn_path.replace("::", "-")
    lv = " {𝓁}" if levels else ""
    return (f"\nfrom Rattle.{crate}.crate.needs use {n}-{goal}-goal\n"
            f"pub {n}-{goal}{lv} : {n}-{goal}-goal {{𝓁}}\n"
            f"{n}-{goal} known = absurd ({strategy})\n")


TARGET = "⦃this_target : ThisTarget⦄"


def with_target(lib: str) -> str:
    """The file with the header that a probe's goal needs: its module takes the target. AnTT refuses the whole file otherwise."""
    if re.search(r"(?m)^mod [^\n]*this_target", lib):
        return lib
    use = "from RattleGenerated.Prelude use ThisTarget\n"
    own = re.search(r"(?m)^mod (\S+)([^\n]*) where[ \t]*$", lib)
    if own:
        return lib[:own.start()] + use + f"mod {own[1]}{own[2]} {TARGET} where" + lib[own.end():]
    at = re.match(r"(?:[ \t]*--[^\n]*\n|[ \t]*\n)*", lib).end()
    return lib[:at] + use + f"mod proofs {TARGET} where\n" + lib[at:]


def reached_tactic(errors: list) -> bool:
    """Whether a refused answer says something of the goal: a tactic saw it and gave up. Any other error is about our text."""
    return any(re.search(r"`(?:omega|grind|grind_qf)\b|does not follow|finds? no proof|found no proof|part of the goal as a lemma", m) for m in errors)


def insert_answer(lib: str, fn_path: str, crate: str, strategy: str, goal: str = GOAL) -> str:
    """Put the `from` line after the file's last top-level import, and the answer at the end. A file whose
    `mod proofs {𝓁} …` header binds the level gets no second `{𝓁}` binder ("level parameter is already in scope")."""
    lib = with_target(lib)
    levels = not re.search(r"(?m)^mod \S+ \{𝓁\}", lib)
    text = answer_text(fn_path, crate, strategy, goal, levels).strip("\n").split("\n")
    imp, body = text[0], "\n".join(text[1:])
    L = lib.rstrip("\n").split("\n")
    last = max((i for i, l in enumerate(L) if l.startswith(("from ", "use ", "mod "))), default=-1)
    while last >= 0 and last + 1 < len(L) and L[last + 1].startswith((" ", "\t")) and L[last + 1].strip():
        last += 1  # the import goes on in indented continuation lines (`from X use` + a list)
    L.insert(last + 1, imp)
    return "\n".join(L) + "\n\n" + body + "\n"


def add_record_field(lib: str, line: int, strategy: str, fields=(GOAL,)) -> str:
    """Insert the probe field(s) right after `record {` on (or near) the given 1-based line of proofs/Lib.antt."""
    L = lib.split("\n")
    add = "".join(f" {f} = λ known. absurd ({strategy});" for f in fields)
    for k in list(range(line - 1, min(line + 5, len(L)))) + list(range(max(0, line - 6), line - 1)):
        if "record {" in L[k]:
            L[k] = L[k].replace("record {", "record {" + add, 1)
            return "\n".join(L)
    raise ValueError("record not found")


def run_one(src_dir, fn_name: str, crate: str, target: str, work, project="PB", task="PB-T019", timeout=1200) -> dict:
    """Probe fn_name of a sandbox copy of a crate in one warm session; returns its observation plus `mod`."""
    from pathlib import Path

    from . import rtscan, sandbox_copy as sc

    work = Path(work)
    mod = sc.make(Path(src_dir), work, crate)
    goals = [goal_name(mod, f, it) for f in sources(mod)[1]
             for it in rtscan.scan_text(f.read_text(), str(f.relative_to(mod))) if it.name == fn_name and eligible(it)[0]]
    if not goals:
        return {"status": "skipped", "reason": "not eligible or not found"}
    res = sc.session({"work": str(work), "cwd": str(mod), "label": f"//:{target}", "crate_dir": str(mod), "root": str(mod),
                      "crate": crate, "timeout": timeout, "goals": goals[-1:]}, project=project, task=task)
    o = res["obs"][-1]
    o["mod"] = str(mod)
    o["runs_total"] = res["runs"]
    return o


def baseline(mod, label: str, project="PB", task="PB-T019", timeout=1200) -> dict | None:
    """None if the crate's `.dev` passes; otherwise the `baseline-refused` observation."""
    from . import devout, sandbox_copy as sc

    rc, out = sc.bazel(mod, "run", [f"{label}.dev"], project=project, task=task, kind="pb.probe.baseline", log="dev.log", timeout=timeout)
    base = devout.parse(out)
    if base["passed"]:
        return None
    # the crate itself is refused (e.g. callers cannot meet a contradictory requires): nothing to certify
    return {"status": "baseline-refused", "errors": [e["message"][:160] for e in base["errors"][:3]],
            "open_goals": [g["name"] for g in base["open_goals"]][:5]}


def sources(crate_dir):
    """(folder, files) of a crate's Rattle code: src/, or the crate's own folder if its root stands there."""
    from pathlib import Path

    for base in (Path(crate_dir) / "src", Path(crate_dir)):
        files = sorted(base.glob("**/*.rt"))
        if files:
            break
    return base, files


def goal_name(crate_dir, target_file, item) -> str:
    """Rattle's goal prefix: the module path from the crate's src/ (lib.rt, main.rt, mod.rt add nothing), then the item."""
    from pathlib import Path

    base = sources(crate_dir)[0]
    build = Path(crate_dir) / "BUILD.bazel"
    root = re.findall(r'\broot = "([^"]+)\.rt"', build.read_text()) if build.exists() else []
    rel = Path(target_file).relative_to(base).with_suffix("")
    mods = [] if str(rel) in root else [p for p in rel.parts if p not in ("lib", "main", "mod")]
    return "-".join(mods + [item.rattle_name or item.item_path.replace("::", "-")])


def probe_in(mod, label: str, crate_dir, target_file, item, crate: str, project="PB", task="PB-T019", timeout=1200,
             check_baseline=True) -> dict:
    """Probe one function of the crate at crate_dir (built as `label` from Bazel module `mod`), one sandbox per run."""
    from . import devout, sandbox_copy as sc

    if check_baseline:
        b = baseline(mod, label, project, task, timeout)
        if b:
            return b

    def dev(only):
        rc, out = sc.bazel(mod, "run", [f"{label}.dev", "--", "--only", only], project=project, task=task,
                           kind="pb.probe.dev", log="dev.log", timeout=timeout)
        return devout.parse(out)
    r = probe_one(dev, crate_dir, target_file, item, crate)
    if r["status"] == "certified-candidate":
        r["mod"] = str(mod)
    return r


LIB = "proofs/Lib.antt"


def pending_answer(r: dict, fn: str):
    """What the probe of `fn` still needs after a `.dev` run: ["record", line, fields, file] (an explicit answer record,
    in proofs/FILE, lacks the probe fields) or ["open", goals]; None if nothing about the probe was reported."""
    for e in r["errors"]:
        fields = [f for f in e["missing_fields"] if is_probe_goal(f)]
        if fields and (e.get("record") or "").split(".")[-1] == f"{fn}-needs":
            rel = "proofs/" + e["file"].split("proofs/")[-1] if e.get("file") and "proofs/" in e["file"] else LIB
            return ["record", e["line"], fields, rel]
    goals = [g["name"] for g in r["open_goals"] if g["function"] == fn and is_probe_goal(g["name"])]
    return ["open", goals] if goals else None


def compose_answers(bases, answers: dict, crate: str, strat):
    """The proofs/ files with every answer in `answers` ({fn: pending_answer}); `strat` is one name or {fn: name}.
    `bases` is {relative path: text} (or proofs/Lib.antt's text alone, and then the result is its text alone)."""
    alone = isinstance(bases, str)
    texts = {LIB: bases} if alone else dict(bases)
    texts.setdefault(LIB, "")
    st = (lambda fn: strat[fn]) if isinstance(strat, dict) else (lambda fn: strat)
    for fn, a in sorted(answers.items()):
        if a[0] == "record":
            f = a[3] if len(a) > 3 else LIB
            texts[f] = add_record_field(texts[f], a[1], st(fn), a[2])
    for fn, a in sorted(answers.items()):
        if a[0] == "open":
            for g in a[1]:
                texts[LIB] = insert_answer(texts[LIB], fn, crate, st(fn), g)
    return texts[LIB] if alone else texts


def read_proofs(crate_dir) -> dict:
    from pathlib import Path

    d = Path(crate_dir)
    return {str(f.relative_to(d)): f.read_text() for f in sorted((d / "proofs").rglob("*.antt"))}


def write_proofs(crate_dir, texts: dict, bases: dict) -> None:
    """Write `texts`; a file that `bases` lacks and `texts` leaves empty is removed again."""
    from pathlib import Path

    d = Path(crate_dir)
    for rel, t in texts.items():
        if rel not in bases and not t:
            (d / rel).unlink(missing_ok=True)
        elif not (d / rel).exists() or (d / rel).read_text() != t:
            (d / rel).write_text(t)
    for rel in bases:
        if rel not in texts:
            (d / rel).write_text(bases[rel])


def restore_proofs(crate_dir, bases: dict) -> None:
    write_proofs(crate_dir, {**bases, LIB: bases.get(LIB, "")}, bases)


def probe_one(dev, crate_dir, target_file, item, crate: str) -> dict:
    """Insert the probe into one function, run `dev(only)`, then try each strategy. Leaves the probe in place when
    the goal closes (for confirmation); the caller restores the files."""
    text = target_file.read_text()
    bases = read_proofs(crate_dir)
    only = goal_name(crate_dir, target_file, item)
    target_file.write_text(apply(text, plan(text, item)))
    runs = []
    r = dev(only)
    if r["passed"]:
        return {"status": "certified-candidate", "strategy": "default", "runs": runs,
                "patch": diff(text, target_file.read_text(), str(target_file.name))}
    answer = pending_answer(r, only)
    if answer is None:
        return {"status": "error", "errors": r["errors"][:3]}
    for strat in STRATEGIES:
        write_proofs(crate_dir, compose_answers(bases, {only: answer}, crate, strat), bases)
        last = dev(only)
        runs.append({"strategy": strat, "passed": last["passed"], "errors": [e["message"][:160] for e in last["errors"][:2]]})
        if last["passed"]:
            return {"status": "certified-candidate", "strategy": strat, "runs": runs, "answer": answer,
                    "patch": diff(text, target_file.read_text(), str(target_file.name))}
        restore_proofs(crate_dir, bases)
    if not all(reached_tactic(x["errors"]) for x in runs):
        return {"status": "error", "errors": ["an answer never reached its tactic"], "runs": runs}
    return {"status": "open", "runs": runs}


def confirm(mod, target: str, project="PB", task="PB-T020", timeout=3600, label: str | None = None, rules_dir=None) -> dict:
    """Fresh output base + fresh ANTT cache + `bazel build`; certified iff exit 0 and the .verdict.axioms file is empty."""
    from pathlib import Path

    from . import sandbox_copy as sc

    mod = Path(mod)
    rc, out = sc.bazel(mod, "build", [label or f"//:{target}"], project=project, task=task, kind="pb.probe.verdict", log="verdict.log",
                       timeout=timeout, fresh_cache=True,
                       post=f"(cat bazel-bin/{target}.verdict.axioms > /work/axioms.txt 2>/dev/null || rm -f /work/axioms.txt)")
    ax = mod.parent / "axioms.txt"
    axioms = ax.read_text().strip() if ax.exists() else None
    from . import buildfile
    rules = [r for rs in buildfile.parse_tree(Path(rules_dir or mod)).values() for r in rs if r.name == target]
    declared = rules[0].attrs if rules else {}
    weak = declared.get("proved") == "False" or declared.get("axioms") not in (None, [], "[]")
    # `.verdict.axioms` exists only when the rule declares `axioms` (rattle/bazel/rules.bzl); otherwise exit 0 is the verdict.
    return {"build_rc": rc, "axioms": axioms, "declared_weak": weak,
            "certified": rc == 0 and not weak and (axioms is None or axioms == "")}


def inner_libraries(root, module: str, seen: set) -> list[str]:
    """The labels of the libraries inside a project that its top targets only depend on: those that have something to ask, and aren't in `seen`."""
    from pathlib import Path

    from . import buildfile
    out = []
    for pkg, rules in buildfile.parse_tree(Path(root)).items():
        p = pkg.strip("/")
        for r in rules:
            label = f"@{module}//{p}:{r.name}"
            if r.kind != "rattle_library" or r.attrs.get("proved") == "False" or label in seen:
                continue
            files = sources(Path(root) / p)[1]
            if any(eligible(it)[0] and "#[test]" not in it.attrs for f in files for it in rtscan.scan_text(f.read_text(errors="replace"), str(f))):
                out.append(label)
    return sorted(out)


def probe_entry(ce: dict, work, project="PB", task="PB-T022", timeout=4 * 3600, inner: set | None = None) -> list[dict]:
    """Probe every function of a corpus entry (PB-T022): one observation per function, eligible or not.
    One warm sandboxed session per crate (pbw.session), then one fresh confirmation build for its candidates."""
    import re
    import subprocess
    from pathlib import Path

    from . import sandbox_copy as sc

    work = Path(work)
    wrap, root = sc.make_entry(ce, work)
    subprocess.run(["chmod", "-R", "u+w", str(root.parent)], check=True)
    obs = []
    targets = re.findall(r'actual = "([^"]+)"', (wrap / "BUILD.bazel").read_text())
    if inner is not None:  # the libraries that the top targets don't name, but for those in `inner`
        targets = inner_libraries(root, targets[0][1:].split("//")[0], inner)
    for actual in targets:
        pkg, target = actual.split("//", 1)[1].split(":")
        crate_dir = root / pkg
        snap = {f: f.read_text() for f in sources(crate_dir)[1] + list(crate_dir.glob("proofs/Lib.antt"))}
        job = {"work": str(work), "cwd": str(wrap), "label": actual, "entry": ce["id"], "crate_dir": str(crate_dir), "root": str(root),
               "crate": target, "timeout": 1200}
        res = sc.session(job, project=project, task=task, timeout=timeout)
        conf = None
        if res["candidates"]:
            conf = confirm(wrap, target, project, task, label=actual, rules_dir=crate_dir)
        for f, t in snap.items():
            f.write_text(t)
        for o in res["obs"]:
            o = {"entry": ce["id"], "target": actual, **o}
            if o["status"] == "certified-candidate":
                o["confirm"] = conf
                o["status"] = "certified" if conf and conf["certified"] else "closed-but-build-fails"
            obs.append(o)
        print(ce["id"], actual, res["mode"], f"runs={res['runs']}", {s: sum(o["status"] == s for o in res["obs"]) for s in {o["status"] for o in res["obs"]}}, flush=True)
    for d in [work / ".bazel", work / "disk-cache", *work.glob("ob.*")]:
        if d.exists():
            subprocess.run(["chmod", "-R", "u+w", str(d)])
            subprocess.run(["rm", "-rf", str(d)])
    return obs
