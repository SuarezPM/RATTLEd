"""What a refusal shows (notes/REFUSALS-PLAN.md): does the contract forbid the changed program, or did only the old proof break?

`strip` takes a function's hand-written answers out of the proofs/ files, `answers` gives its open goals to tactics, and
`run_job` does both for each change in one warm session (it runs inside the sandbox, see session.py)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import probe

DECL = re.compile(r"^(\s*)((?:(?:abbrev|unfoldable) )?pub (?:(?:abbrev|unfoldable) )?|(?:abbrev|unfoldable) )?([^\s{}():;,.=]+)(?=[ \t]*(?:\{|:))")
TACTICS = ["grind_qf", "omega", "grind", "grind (elements, lengths)", "search"]
IMPORTS = {"grind (elements, lengths)": "from native.List use elements, lengths"}


def mine(name: str, fn: str, others: set) -> bool:
    """Whether an answer called `name` belongs to `fn`: `fn` or `fn-GOAL`, and no longer function name fits."""
    fits = lambda f: name == f or name.startswith(f + "-")
    return fits(fn) and not any(len(o) > len(fn) and fits(o) for o in others)


def strip(text: str, fn: str, others: set) -> tuple[str, list[str]]:
    """The proofs/ file without the declarations that answer `fn`, and their names."""
    out, gone, name, indent = [], [], None, 0
    for line in text.split("\n"):
        lead = len(line) - len(line.lstrip())
        m = DECL.match(line)
        if name is not None:
            # A clause of the same name, a deeper line, an empty one, or its `unfolding` belongs to it.
            word = re.split(r"[\s{(:]", line.strip(), maxsplit=1)[0]
            if not line.strip() or lead > indent or word in (name, "unfolding"):
                continue
            name = None
        if m and m[2] and mine(m[3], fn, others):
            name, indent = m[3], lead
            gone.append(name)
            continue
        out.append(line)
    return "\n".join(out), gone


def answers(lib: str, fn: str, crate: str, goals: list[str], tactic: str) -> str:
    for g in goals:
        lib = probe.insert_answer(lib, fn, crate, "@", g).replace("known = absurd (@)", f"known = {tactic}")
    if tactic in IMPORTS:
        L = lib.split("\n")
        at = next(i for i, l in enumerate(L) if l.startswith("mod ")) + 1
        lib = "\n".join(L[:at] + [IMPORTS[tactic]] + L[at:])
    return lib


def summary(r: dict) -> dict:
    return {"passed": r["passed"], "open": [g["name"] for g in r["open_goals"]],
            "errors": [f"{(e['file'] or '').split('proofs/')[-1]}:{e['line']}: {e['message'][:160]}" for e in r["errors"][:4]]}


def one(s, crate_dir: Path, crate: str, m: dict, others: set) -> dict:
    fn, bases, runs = m["goal"], probe.read_proofs(crate_dir), []
    inv = "proofs/Invariants.antt"

    def dev(tag):
        r = s.dev(fn)
        runs.append({"step": tag, **summary(r)})
        return r

    r = dev("again")
    if r["passed"]:
        return {"answer": "not-refused", "runs": runs}
    texts, gone = {}, []
    for rel, t in bases.items():
        texts[rel], g = (t, []) if rel == inv else strip(t, fn, others)
        gone += g
    res = {"stripped": gone, "runs": runs, "answer": "open"}
    try:
        if gone:
            probe.write_proofs(crate_dir, texts, bases)
            r = dev("stripped")
            if r["passed"]:
                return {**res, "answer": "allowed", "by": "the project's tactic"}
        goals = [g["name"] for g in r["open_goals"] if g["function"] == fn]
        if not goals:
            return {**res, "why": "no open goal"}
        for t in TACTICS:
            if not goals:
                break
            lib = answers(texts.get(probe.LIB, ""), fn, crate, goals, t)
            probe.write_proofs(crate_dir, {**texts, probe.LIB: lib}, bases)
            r = dev(t)
            if r["passed"]:
                return {**res, "answer": "allowed", "by": t}
            bad = {i for i in goals if any(i in e["message"] for e in r["errors"])}
            L = lib.split("\n")
            for e in r["errors"]:
                if e["file"] and e["file"].endswith("proofs/Lib.antt") and e["line"]:
                    near = next((i for i in goals for k in range(e["line"], max(0, e["line"] - 4), -1) if L[k - 1].startswith(f"{fn}-{i} known")), None)
                    bad |= {near} - {None}
            if bad and bad < set(goals):  # this tactic closed some: keep its answers, and ask the next one for the rest
                texts[probe.LIB] = answers(texts.get(probe.LIB, ""), fn, crate, [g for g in goals if g not in bad], t)
                goals = [g for g in goals if g in bad]
        return {**res, "left": goals}
    finally:
        probe.restore_proofs(crate_dir, bases)


def run_job(job: dict, s) -> dict:
    crate_dir, rows = Path(job["crate_dir"]), []
    base = s.dev()
    if not base["passed"]:
        return {"baseline": summary(base), "rows": []}
    out = Path(job["work"], "rows.jsonl")
    out.unlink(missing_ok=True)
    for m in job["mutants"]:
        f = Path(m["file"])
        orig = f.read_text()
        assert orig[m["start"]:m["end"]] == m["original"], m["mutant_id"]
        f.write_text(orig[:m["start"]] + m["replacement"] + orig[m["end"]:])
        try:
            row = {"mutant_id": m["mutant_id"], **one(s, crate_dir, job["crate"], m, set(job["functions"]))}
        finally:
            f.write_text(orig)
        rows.append(row)
        with out.open("a") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"baseline": "passed", "rows": rows, "runs": s.runs}


# Goals of the proof at hand, not of the contract: a loop's invariant or measure, and a `prove!` in the body.
NOT_ASKED = re.compile(r"^(?:.*-)?(?:loop-|prove(?:-|$))|-measure$|-smaller$|-finite$|^(?!.*returns).*-(?:init|preserved)$")


def on_a_loop(text: str, source: str) -> set[str]:
    """Loops whose facts a certificate takes for its state: `loop-x`, or the label of a loop in the source. Another
    invariant could exclude that state, so such a certificate says nothing of the contract."""
    labels = re.findall(r"'(\w+)\s*:\s*(?:loop|while|for)\b", source)
    return set(re.findall(r"\bloop-[\w-]+(?=\s*=)", text)) | {x for x in labels if re.search(rf"(?<![\w-]){re.escape(x)}\s*=\s*record\b", text)}
SENTINEL = "sentinel-of-the-harness"
BANNED = re.compile(r"\baxiom\b|postulate|\bforbidden\s*(?:\{[^}]*\}\s*)?:|sentinel-of|proved\s*=\s*False|unproved|native-extensions")


def forbidden_file(fn: str, crate: str, goal: str, imports: str, lemmas: str, body: str, words: bool = False) -> str:
    """The statement is the harness's: an agent gives imports, lemmas and the clause. The last declaration is false on purpose: its
    error, alone, shows that AnTT read the file to the end. With `words` the clause gets what a crate for x86-64 knows of its target."""
    more = """from RattleGenerated.Prelude use usize_bits, ◌^◌, ◌≡◌
from RattleLanguage.Target use address_space, bits64
""" if words else ""
    facts = """
record TargetFacts : Type 0 where
  width : address_space this_target.target ≡ 2 ^ usize_bits
  pointer : this_target.target.pointer_size ≡ bits64
  space : address_space this_target.target ≡ 2 ^ 64
""" if words else ""
    return f"""from RattleGenerated.Prelude use ThisTarget
mod Forbidden {{𝓁}} ⦃this_target : ThisTarget⦄ where
from Rattle.core.specs use ThisCall
from Rattle.{crate}.crate.needs use {fn}-{goal}-goal
{more}{imports.strip()}
{facts}
{lemmas.strip()}

forbidden : ThisCall → {"TargetFacts → " if words else ""}{fn}-{goal}-goal {{𝓁}} → ⊥
{body.strip()}

{SENTINEL} : ⊥
{SENTINEL} = tt
"""


def run_file(fn: str, crate: str, args: str, result: str, requires: bool, params: str, imports: str, lemmas: str, body: str, words: bool, public: bool, whole: bool = False) -> str:
    """Evidence (b) of the plan: the contract is false of an input and a result. That the changed function gives that result is what
    `run_test` checks. `params` is the record of generic parameters, mostly `record { }`. With `whole` the
    contract is taken with what the types say (an invariant of the result's type, a range), and not only as its clauses are written."""
    t = forbidden_file(fn, crate, "returns", imports, lemmas, body, words)
    facts = "TargetFacts → " if words else ""
    t = t.replace(f"from Rattle.{crate}.crate.needs use {fn}-returns-goal\n", f"from Rattle.{crate}.{'' if public else 'crate.'}contracts use {fn}-ensures-as-written" + (f", {fn}-requires-as-written" if requires else "") + "\n")
    needed = f"needed : (call : ThisCall) → {facts}{fn}-requires-as-written {{𝓁}} ({params}) call {args}\n" if requires else ""
    old = f"forbidden : ThisCall → {facts}{fn}-returns-goal {{𝓁}} → ⊥\n{body.strip()}\n"
    assert old in t
    first, _, second = body.partition("forbidden call")
    t = t.replace(old, (needed + first.strip() + "\n\n" if requires else "") +
                     f"forbidden : (call : ThisCall) → {facts}{fn}-ensures-as-written {{𝓁}} ({params}) call {args} {result} → ⊥\nforbidden call{second.rstrip()}\n")
    return t.replace("-as-written", "") if whole else t


def run_test(setup: str, call: str, check: str) -> str:
    """Two tests at the end of the function's file: the result is what was said, and the same check fails when it is turned round."""
    one = lambda name, c: f"    #[test]\n    fn {name}() {{\n        {setup}\n        let got = {call};\n        assert!({c});\n    }}\n"
    return "\n#[cfg(test)]\nmod refusal_run {\n    use super::*;\n" + one("the_run", check) + one("the_run_turned_round", f"!({check})") + "}\n"


def ran(out: str) -> dict:
    """What the harness printed of the two tests."""
    ok = lambda n: bool(re.search(rf"(?m)^ok\s+\S*refusal_run\W+{n}\s*$", out))
    return {"the_run": ok("the_run"), "turned_round": ok("the_run_turned_round")}


def judge(kind: str, text: str, fn: str, r: dict) -> dict:
    """Whether the run `r` bears the certificate out."""
    if kind == "allowed":
        return {"accepted": r["passed"]}
    own = [e for e in r["errors"] if e["file"] and e["file"].endswith("Forbidden.antt")]
    last = len(text[:text.index(f"{SENTINEL} = tt")].split("\n"))
    real = [e for e in own if e["line"] != last]
    return {"accepted": len(own) == 1 and not real, "own": [f"{e['line']}: {e['message'][:300]}" for e in real[:6]]}


def register(lib: str) -> str:
    from .restate import declare
    return declare(probe.with_target(lib)).replace("mod PbwGuarantee", "mod Forbidden")


def serve(job: dict, s) -> dict:
    """Step 2, inside the sandbox: a warm session that answers requests from the host, one file each, until `stop` or an idle half hour."""
    import time

    crate_dir, work = Path(job["crate_dir"]), Path(job["work"])
    req, res = work / "req", work / "res"
    muts, bases, others = {m["mutant_id"]: m for m in job["mutants"]}, probe.read_proofs(crate_dir), set(job["functions"])
    n, idle = 0, time.time()
    while not (req / "stop").exists() and time.time() - idle < 1800:
        todo = [p for p in sorted(req.glob("*.json")) if not (res / p.name).exists()]
        if not todo:
            time.sleep(0.3)
            continue
        q = json.loads(todo[0].read_text())
        m = muts[q["mutant_id"]]
        f, fn = Path(m["file"]), m["goal"]
        orig = f.read_text()
        texts = {rel: t if rel == "proofs/Invariants.antt" else strip(t, fn, others)[0] for rel, t in bases.items()}
        new = q.get("files") or {}
        try:
            assert orig[m["start"]:m["end"]] == m["original"], m["mutant_id"]
            f.write_text(orig[:m["start"]] + m["replacement"] + orig[m["end"]:])
            if q["kind"] in ("forbidden", "run"):
                new = {"proofs/Forbidden.antt": new["proofs/Forbidden.antt"], probe.LIB: register(texts.get(probe.LIB, ""))}
            for rel in new:
                (crate_dir / rel).parent.mkdir(parents=True, exist_ok=True)
            probe.write_proofs(crate_dir, {**texts, **new}, bases)
            r = s.dev(fn)
            out = {**summary(r), "text": "\n".join(l for l in s.last.split("INFO: Running command line")[-1].split("\n")[1:])[:14000]}
            if q["kind"] != "look":
                out |= judge("forbidden" if q["kind"] == "run" else q["kind"], new.get("proofs/Forbidden.antt", ""), fn, r)
            if q["kind"] == "run" and out["accepted"]:
                probe.restore_proofs(crate_dir, bases)
                for name, body in (("changed", f.read_text()), ("original", orig)):
                    f.write_text(body.rstrip("\n") + "\n" + q["test"])
                    _, said = s.test("//:pbw_refusal_run", all_output=True)
                    out[name] = {**ran(said), "says": "\n".join(l for l in said.splitlines() if "refusal_run" in l or l.startswith("error"))[:1500]}
                # The original keeps its contract, so there the same check has to fail: a slip between the two spellings of an input shows here.
                want = {"changed": (True, False), "original": (False, True)}
                bad = [n for n, w in want.items() if (out[n]["the_run"], out[n]["turned_round"]) != w]
                if bad:
                    out |= {"accepted": False, "text": "AnTT accepts the claim about the contract, but the run doesn't bear it out: " + "; ".join(
                        f"in the {n} program the check should {'hold' if want[n][0] else 'fail'}. It printed:\n{out[n]['says']}" for n in bad)}
        except Exception as x:  # told to the host, which decides
            out = {"accepted": False, "crash": repr(x)[:300]}
        finally:
            f.write_text(orig)
            for rel in new:
                if rel not in bases:
                    (crate_dir / rel).unlink(missing_ok=True)
            probe.restore_proofs(crate_dir, bases)
        tmp = res / (todo[0].name + ".tmp")
        tmp.write_text(json.dumps(out, ensure_ascii=False))
        tmp.rename(res / todo[0].name)
        n, idle = n + 1, time.time()
    return {"baseline": "not asked", "rows": [], "served": n}


def entry(entry_id: str, work: Path, sample: list[dict], task: str = "PB-T048", mode: str = "refusals", drive=None) -> list[dict]:
    """One entry of the corpus: a copy of its checkout, and a session for each of its crates that the sample touches."""
    import subprocess

    from rattle_lab import corpus as labcorpus

    from . import mutate, rtscan, sandbox_copy as sc
    ce = next(e for e in labcorpus.load("v1") if e["id"] == entry_id)
    wrap, root = sc.make_entry(ce, Path(work))
    subprocess.run(["chmod", "-R", "u+w", str(root.parent)], check=True)
    out = []
    actuals = re.findall(r'actual = "([^"]+)"', (wrap / "BUILD.bazel").read_text())
    want = {s["mutant_id"]: s for s in sample if s["entry"] == entry_id}
    for actual in actuals:
        pkg, target = actual.split("//", 1)[1].split(":")
        crate_dir = root / pkg
        found, functions = [], set()
        for f in probe.sources(crate_dir)[1]:
            text, rel = f.read_text(), str(f.relative_to(root))
            items = {it.item_path: it for it in rtscan.scan_text(text, rel)}
            functions |= {probe.goal_name(crate_dir, f, it) for it in items.values()}
            for m in mutate.candidates(text, rel):
                w = want.get(m.mutant_id)
                if w and m.item_path in items and w["target"] in (None, actual) and probe.goal_name(crate_dir, f, items[m.item_path]) == w["goal"]:
                    found.append({**w, "file": str(f), "start": m.start, "end": m.end, "original": m.original, "replacement": m.replacement})
        if not found:
            continue
        for w in found:
            want.pop(w["mutant_id"], None)
        d = Path(work) / f"s-{target}"
        d.mkdir(exist_ok=True)
        job = {"mode": mode, "work": str(work), "cwd": str(wrap), "label": actual, "crate": target, "entry": entry_id, "crate_dir": str(crate_dir),
               "root": str(root), "mutants": found, "functions": sorted(functions), "timeout": 1200}
        if drive and not (wrap / "BUILD.bazel").read_text().count("pbw_refusal_run"):
            b = wrap / "BUILD.bazel"
            b.write_text('load("@rattle//bazel:rules.bzl", "rattle_test")\n' + b.read_text() + f'\nrattle_test(name = "pbw_refusal_run", crate = "{actual}", proved = False)\n')
        if drive:  # the host talks to the session through two folders while it runs
            import shutil
            import threading
            for x in ("req", "res"):
                shutil.rmtree(Path(work) / x, ignore_errors=True)
                (Path(work) / x).mkdir()
            t = threading.Thread(target=drive, args=(job,))
            t.start()
            sc.session(job, project="PB", task=task)
            t.join()
            continue
        res = sc.session(job, project="PB", task=task)
        out += [{"entry": entry_id, "target": actual, **r} for r in res["rows"]] or [{"entry": entry_id, "target": actual, "error": res["baseline"]}]
    out += [{"entry": entry_id, "mutant_id": i, "error": "not found"} for i in want]
    return out


def main(argv: list[str]) -> int:
    """python -m pbw.refusals OUT ENTRY…: step 1 for these entries of the sample."""
    from rattle_lab.paths import DATA as LAB

    out, only = Path(argv[0]), argv[1:]
    sample = json.loads((Path(__file__).resolve().parents[2] / "data" / "refusals.sample.json").read_text())
    done = {json.loads(l)["entry"] for l in out.read_text().splitlines()} if out.exists() else set()
    for e in dict.fromkeys(s["entry"] for s in sample):
        if e in done or (only and not any(x in e for x in only)):
            continue
        try:
            rows = entry(e, LAB / "scratch" / "pb-refusals" / e.split(":")[1].split("@")[0], sample)
        except Exception as x:  # recorded, not fatal
            rows = [{"entry": e, "error": repr(x)[:400]}]
        with out.open("a") as fh:
            fh.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        print(e, [r.get("answer") or r.get("error") for r in rows], flush=True)
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))
