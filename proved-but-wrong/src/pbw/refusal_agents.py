"""Step 2 of notes/REFUSALS-PLAN.md: agents write certificates for the refusals that step 1 left open, and the harness checks them.
python -m pbw.refusal_agents MODEL STEP1.jsonl OUT.jsonl ENTRY… : one warm sandboxed session for each crate, up to ROUNDS answers for each change."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rattle_lab.paths import DATA as LAB

from . import probe, refusals, rtscan
from .second_rater import REPO, ROLE, language
from .second_rater import ask as ask_opencode

PROMPT = Path(__file__).parent / "prompts" / "refusals.md"
ROUNDS, LIMIT = 10, 60_000

WORDS = """
# The target

This crate knows its target's word size, so for this case the statement is `forbidden : ThisCall → TargetFacts → GOAL → ⊥`, and your clause starts with `forbidden call facts claim = `. Our file declares, above your lemmas:

record TargetFacts : Type 0 where
  width : address_space this_target.target ≡ 2 ^ usize_bits
  pointer : this_target.target.pointer_size ≡ bits64
  space : address_space this_target.target ≡ 2 ^ 64

`usize_bits`, `address_space`, `bits64`, `◌^◌` and `◌≡◌` are imported there. In the record of known facts, `target` and `target-width` aren't fields; where a proof about `address_space` is asked, use `facts`, as in `omega facts.space` or `rw facts.space ..`. A slice argument is `record { now = [ 49, 50 ] }`.
"""


def ask(model: str, text: str, with_language: bool) -> str:
    """`claude:MODEL:EFFORT` asks Claude Code, any other name OpenCode: no tools, none of the user's settings, an empty folder. The
    answer comes back in the form of OpenCode's events."""
    if not model.startswith("claude:"):
        return ask_opencode(model, text, with_language)
    _, name, effort = model.split(":")
    with tempfile.TemporaryDirectory(prefix="asked-") as d:
        role = Path(d) / "system.md"
        role.write_text(ROLE + (language() if with_language else ""))
        r = subprocess.run(["claude", "-p", "--model", name, "--effort", effort, "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
                            "--output-format", "json", "--system-prompt-file", str(role)], cwd=d, input=text, capture_output=True, text=True, timeout=600)
    out = json.loads(r.stdout)
    if out.get("is_error"):
        raise RuntimeError("asked: " + str(out.get("result"))[:200])
    return json.dumps({"type": "text", "part": {"text": out["result"]}})


def answer(events: str) -> dict:
    es = [json.loads(l) for l in events.splitlines() if l.startswith("{")]
    if any("tool" in e["type"] for e in es):
        raise ValueError("the agent called a tool")
    text = "".join(e["part"]["text"] for e in es if e["type"] == "text")
    for i in [m.start() for m in re.finditer(r"\{\s*\"answer\"", text)][::-1]:
        try:
            return json.JSONDecoder(strict=False).raw_decode(text[i:])[0]
        except json.JSONDecodeError:
            continue
    raise ValueError(f"no answer in {text[-200:]!r}")


def material(job: dict, m: dict) -> str:
    """The changed file, the specs and the proofs, each whole while they fit; the changed function always."""
    crate = Path(job["crate_dir"])
    src = Path(m["file"]).read_text()
    new = src[:m["start"]] + m["replacement"] + src[m["end"]:]
    it = next(i for i in rtscan.scan_text(new, "x") if i.line_start <= m["line"] <= i.line_end)
    L = new.split("\n")
    parts = [f"=== the changed function, in {Path(m['file']).relative_to(crate)}; line {m['line']}: `{m['original']}` became `{m['replacement']}` ===\n" + "\n".join(L[max(0, it.line_start - 12):it.line_end + 1])]
    size = len(parts[0])
    rest = [(f"src: {Path(m['file']).relative_to(crate)}, whole", new)] + [(str(p.relative_to(crate)), p.read_text()) for d in ("specs", "proofs") for p in sorted((crate / d).rglob("*.antt"))]
    for n, t in rest:
        if n.startswith("proofs/") and not n.endswith("Invariants.antt"):
            t = refusals.strip(t, m["goal"], set(job["functions"]))[0]
        if size + len(t) < LIMIT:
            parts.append(f"=== {n} ===\n{t}")
            size += len(t)
    return "\n\n".join(parts)


def incomplete(model: str, files: dict, test: str) -> str | None:
    """What a run's check leaves out of the result that the certificate names, or None. Asked of the model, since the two are in two notations."""
    f = files["proofs/Forbidden.antt"]
    said = re.search(r"\nforbidden : (.*?) → ⊥\n", f, re.S)[1]
    q = f"{PROMPT.with_name('refusal-run.md').read_text()}\nStatement of the proof (function, then ARGS, then RESULT last):\n{said}\n\nDefinitions beside it:\n{f[:6000]}\n\nThe run:\n{test.split('fn the_run_turned_round')[0]}"
    a = json.loads(re.search(r"\{.*\}", json.loads(ask(model, q, False).splitlines()[-1])["part"]["text"], re.S)[0])
    return None if a.get("complete") and a.get("same") else str(a.get("why"))


def signature(m: dict) -> tuple[bool]:
    """What `run_file` has to know of the function: whether it has `requires`."""
    src = Path(m["file"]).read_text()
    it = next(i for i in rtscan.scan_text(src, "x") if i.line_start <= m["line"] <= i.line_end)
    return (any(c.kind == "requires" for c in it.clauses),)


def public(m: dict) -> bool:
    src = Path(m["file"]).read_text()
    it = next(i for i in rtscan.scan_text(src, "x") if i.line_start <= m["line"] <= i.line_end)
    return bool(re.search(r"\bpub\s+(?:const\s+|unsafe\s+|async\s+)*fn\b", "\n".join(src.split("\n")[it.line_start - 1:it.line_start + 3])))


class Client:
    def __init__(self, work: Path):
        self.work, self.n, self.lock = work, 0, threading.Lock()

    def __call__(self, q: dict, wait: float = 1500) -> dict:
        with self.lock:
            self.n += 1
            name = f"{self.n:05d}.json"
        tmp = self.work / "req" / (name + ".tmp")
        tmp.write_text(json.dumps(q, ensure_ascii=False))
        tmp.rename(self.work / "req" / name)
        end = time.time() + wait
        while time.time() < end:
            if (self.work / "res" / name).exists():
                return json.loads((self.work / "res" / name).read_text())
            time.sleep(0.5)
        raise TimeoutError(name)


def solve(model: str, job: dict, m: dict, client: Client, log: Path) -> dict:
    look = client({"mutant_id": m["mutant_id"], "kind": "look"})
    if look.get("passed"):
        return {"answer": "allowed", "by": "the project's tactic", "rounds": 0}
    text = f"{PROMPT.read_text()}\n\n# The case\n\nCrate: `{job['crate']}`. Function: `{m['goal']}`.\n\n{material(job, m)}\n\n=== what the prover says ===\n{look['text']}\n"
    said, tried = "", []
    words = "target-width :" in look["text"]
    if words:
        text += WORDS
    for k in range(1, ROUNDS + 1):
        try:
            a = answer(ask(model, text + said, True))
        except Exception as x:  # noqa: BLE001
            if "limit" in repr(x):  # no answer of the case: it is asked again another time
                raise
            tried.append({"round": k, "error": repr(x)[:200]})
            continue
        row = {"round": k, "answer": a}
        tried.append(row)
        if a.get("answer") not in ("forbidden", "allowed", "run"):
            if sum((x.get("answer") or {}).get("answer") not in ("forbidden", "allowed", "run") for x in tried if "answer" in x) >= 3:
                break
            said += "\n\n# Your last answer\n\nunknown. Look once more for a concrete input, and use `?name` holes to see types."
            continue
        given = json.dumps(a, ensure_ascii=False)
        why, more = None, {}
        if a["answer"] == "run":
            f = {x: str(a.get(x) or "") for x in ("imports", "lemmas", "body", "args", "result", "params", "setup", "call", "check")}
            if refusals.BANNED.search("\n".join(f[x] for x in ("imports", "lemmas", "body", "args", "result", "params"))):
                why = "The text has something that isn't allowed."
            elif m["goal"].split("-")[-1] not in f["call"] or "forbidden call" not in f["body"]:
                why = "`call` has to call the changed function, and `body` needs a clause that starts with `forbidden call`."
            else:
                try:
                    files = {"proofs/Forbidden.antt": refusals.run_file(m["goal"], job["crate"], f["args"], f["result"], *signature(m), f["params"] or "record { }", f["imports"], f["lemmas"], f["body"], words, public(m), a.get("contract") == "whole")}
                except AssertionError:
                    why = "The clauses can't be put in the file."
                more = {"test": refusals.run_test(f["setup"], f["call"], f["check"])}
        elif a["answer"] == "forbidden":
            goal = str(a.get("goal", "")).removeprefix(m["goal"] + "-").removesuffix("-goal")
            own = "\n".join(str(a.get(x) or "") for x in ("imports", "lemmas", "body"))
            if refusals.BANNED.search(own):
                why = "The text has something that isn't allowed (an axiom, or a second `forbidden :`)."
            elif refusals.NOT_ASKED.search(goal):
                why = "This goal belongs to the proof at hand (a loop's invariant or a `prove!`), and not to the contract. Its falsehood doesn't count. Choose an `ensures` goal (`returns…`), or one that every program has: overflow, an index, a cast, or a callee's `requires`."
            elif refusals.on_a_loop(own, Path(m["file"]).read_text()):
                why = "Your state comes from a loop's invariant, and another invariant could exclude it. That can't be used. Take a goal before the loop, or a concrete run."
            files = {"proofs/Forbidden.antt": refusals.forbidden_file(m["goal"], job["crate"], goal, *(str(a.get(x) or "") for x in ("imports", "lemmas", "body")), words)}
        else:
            files = {k2: v for k2, v in (a.get("files") or {}).items() if re.fullmatch(r"proofs/[\w/]+\.antt", k2)}
            if not files or any(re.search(r"\baxiom\b|postulate", v) for v in files.values()):
                why = "No usable file, or an axiom."
        if why is None:
            r = client({"mutant_id": m["mutant_id"], "kind": a["answer"], "files": files, **more})
            row["accepted"] = r.get("accepted")
            row["errors"] = r.get("own") or r.get("errors")
            if r.get("accepted") and a["answer"] == "run" and (left := incomplete(model, files, more["test"])):
                row["accepted"], r = False, {"text": f"AnTT and the run agree, but CHECK has to fix the whole result and every `&mut` argument's new value: {left}"}
            if r.get("accepted"):
                log.write_text(json.dumps(tried, ensure_ascii=False, indent=1))
                return {"answer": "allowed" if a["answer"] == "allowed" else "forbidden", "way": a["answer"], "goal": a.get("goal"), "input": a.get("input") or a.get("args"), **more, "by": model, "rounds": k, "files": files,
                        "callee": bool(re.search(r"\bresult *=", files.get("proofs/Forbidden.antt", "")))}
            why = r.get("crash") or r.get("text", "")[:9000]
        said = said[-24000:] + f"\n\n# Your answer {k}\n\n{given[:6000]}\n\n# It was refused\n\n{why}\n\nAnswer again, with one JSON object."
    log.write_text(json.dumps(tried, ensure_ascii=False, indent=1))
    return {"answer": "open", "last": (tried[-1].get("answer") or {}).get("answer") if tried else None, "rounds": len(tried)}


def main(argv: list[str]) -> int:
    model, step1, out, only = argv[0], Path(argv[1]), Path(argv[2]), argv[3:]
    sample = {(s["entry"], s["mutant_id"]): s for s in json.loads((REPO / "data" / "refusals.sample.json").read_text())}
    done = {(r["entry"], r["mutant_id"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    todo: dict[str, list[dict]] = {}
    for r in map(json.loads, step1.read_text().splitlines()):
        k = (r["entry"], r.get("mutant_id"))
        if r.get("answer") == "open" and k not in done and any(x in r["entry"] for x in only):
            todo.setdefault(r["entry"], []).append(sample[k])
    raw = LAB / "scratch" / "pb-refusals" / "raw" / re.sub(r"[/:]", "-", model.removeprefix("opencode-go/"))
    raw.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()

    def drive(job: dict) -> None:
        client = Client(Path(job["work"]))
        with ThreadPoolExecutor(6) as pool:
            def one(m):
                try:
                    r = solve(model, job, m, client, raw / f"{m['mutant_id']}.json")
                except Exception as x:  # noqa: BLE001 — recorded
                    r = {"answer": "open", "error": repr(x)[:300]}
                with lock, out.open("a") as fh:
                    fh.write(json.dumps({"entry": job["entry"], "mutant_id": m["mutant_id"], "fn": m["goal"], **r}, ensure_ascii=False) + "\n")
                print(m["mutant_id"], m["goal"], r["answer"], r.get("rounds"), r.get("last") or r.get("error") or "", flush=True)
            list(pool.map(one, job["mutants"]))
        (Path(job["work"]) / "req" / "stop").write_text("")

    for e, ms in todo.items():
        refusals.entry(e, LAB / "scratch" / "pb-refusals" / ("ag-" + e.split(":")[1].split("@")[0]), ms, mode="serve", drive=drive)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
