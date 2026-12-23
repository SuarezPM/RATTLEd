"""PB-T042: a second rater that is another model in another harness (OpenCode), blind to the first one's labels.

It gets the stored prompt (prompts/triage.md), the project's documents, the function with its contract, and the changes.
It runs in an empty folder with every tool denied, and without the user's own OpenCode settings and instructions. An answer
after a tool call is refused. With --language it also gets Rattle's guide, its two skills and its list of contracts that
mislead, since no model has seen the language. The raw answers stay in data/second-rater/.
Usage: python -m pbw.second_rater MODEL [--language] [--v2] [CASE-SUBSTRING…]

--v2 asks round 2's question (prompts/triage-v2.md): whether the documents disclose the limit, with a sentence that is
looked up in the material. Its labels are in data/labels.v2.jsonl. Round 1's κ was too low, so the criteria were revised.

Passes on 2026-12-22, all with the same prompts/triage.md: `…/MODEL` ran with the user's settings (commit b164f7a),
`…/MODEL/clean` without them, `…/MODEL/clean+rattle` without them and with the language."""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rattle_lab.paths import DATA as LAB, ROOT

from . import probe, rtscan, triage

REPO = Path(__file__).resolve().parents[2]
PROMPT = Path(__file__).parent / "prompts" / "triage.md"
PROMPT2 = PROMPT.with_name("triage-v2.1.md")  # 2.1 of 2026-12-22: a quote of the contract itself is no disclosure (3 of 42 answers to 2 were that)
ROLE = "You label cases from the text that you are given. You have no tools. Answer in English."
DENY = {"*": "deny"}
LIMIT = 120_000  # characters of documents


def language() -> str:
    """What a reader of contracts needs of Rattle, from its own repository at the pinned commit."""
    r = ROOT / "rattle"
    lines = (r / "rattle/docs/THREAT_MODEL_DETAILS.md").read_text().splitlines()
    at = lines.index("### Contracts that mislead")
    end = next(i for i in range(at + 1, len(lines)) if lines[i].startswith("#"))
    parts = [("rattle/docs/GUIDE.md", (r / "rattle/docs/GUIDE.md").read_text()), ("skills/rattle/SKILL.md", (r / "skills/rattle/SKILL.md").read_text()),
             ("skills/antt/SKILL.md", (r / "skills/antt/SKILL.md").read_text()), ("rattle/docs/THREAT_MODEL_DETAILS.md, one section", "\n".join(lines[at:end]))]
    return "\n\nRattle is a new language that you haven't seen. This is its own documentation, for reading the contracts:\n\n" + "\n\n".join(f"=== {n} ===\n{t}" for n, t in parts)


def config(with_language: bool) -> dict:
    return {"$schema": "https://opencode.ai/config.json", "share": "disabled", "permission": DENY,
            "agent": {"rater": {"mode": "primary", "temperature": 0, "prompt": ROLE + (language() if with_language else ""), "permission": DENY}}}


def documents(checkout: Path, limit: int = LIMIT) -> str:
    """README.md first, then the other English documents of the root and of docs/, whole, up to the limit."""
    rest = [p for p in sorted([*checkout.glob("*.md"), *checkout.glob("docs/*.md")]) if p.name != "README.md" and not re.search(r"\.zh|CHANGELOG|AGENTS|CLAUDE|CONTRIBUTING|CODE_OF", p.name)]
    out, size = [], 0
    for p in [checkout / "README.md", *rest]:
        text = p.read_text(errors="replace") if p.exists() else ""
        if text and size + len(text) <= limit:
            out.append(f"=== {p.relative_to(checkout)} ===\n{text}")
            size += len(text)
    return "\n\n".join(out)


def function(checkout: Path, goal: str) -> tuple[Path, str, int]:
    """(file, the function's text with its attributes and docs, the number of its first line)."""
    for f in sorted(checkout.glob("**/src/**/*.rt")):
        crate = next(p for p in f.parents if p.name == "src").parent
        text = f.read_text(errors="replace")
        for it in rtscan.scan_text(text, str(f.relative_to(checkout))):
            if probe.goal_name(crate, f, it) == goal:
                lines, a = text.splitlines(), it.line_start
                while a > 1 and re.match(r"\s*(///|#\[|//)", lines[a - 2]):
                    a -= 1
                return f, "\n".join(lines[a - 1:it.line_end]), a
    raise LookupError(goal)


def question(case: str, mutants: list[dict], prompt: Path = PROMPT) -> str:
    entry, _, goal = case.partition("#")
    checkout = LAB / "corpus" / "checkouts" / entry.removeprefix("ce:").replace("@", "_")
    f, text, first = function(checkout, goal)
    head = [l for l in f.read_text(errors="replace").splitlines()[:40] if l.startswith("//!")]
    changes = "\n".join(f"- line {m['line']}: `{m['original']}` becomes `{m['replacement']}`" for m in mutants)
    return (f"{prompt.read_text()}\n\n# The project's documents\n\n{documents(checkout)}\n\n# The function, {f.relative_to(checkout)} from line {first}\n\n"
            + ("\n".join(head) + "\n\n" if head else "") + f"```\n{text}\n```\n\n# The changes that the proof accepts and the tests refuse\n\n{changes}\n")


def answer(events: str) -> dict:
    """The label in OpenCode's events. A tool call, or anything but one JSON object with a known class, is an error."""
    es = [json.loads(l) for l in events.splitlines() if l.startswith("{")]
    if any("tool" in e["type"] for e in es):
        raise ValueError("the rater called a tool")
    text = "".join(e["part"]["text"] for e in es if e["type"] == "text")
    m = re.search(r"\{.*\}", text, re.S)
    r = json.loads(m[0]) if m else {}
    if r.get("class") not in triage.CLASSES or not isinstance(r.get("why"), str):
        raise ValueError(f"no label in {text[:200]!r}")
    return {"class": r["class"], "note": r["why"]}


def readable(q: str) -> str:
    """The material that can disclose something: the documents and the comments with the function, and not its contract or code."""
    docs, code = q.split("# The project's documents", 1)[1].split("\n# The function, ", 1)
    return docs + "\n\f\n" + "\n".join(l for l in code.split("\n# The changes that", 1)[0].splitlines() if re.match(r"\s*//", l))


def answer2(events: str, material: str) -> dict:
    """Round 2's label. A quote that isn't in the material makes it no answer."""
    es = [json.loads(l) for l in events.splitlines() if l.startswith("{")]
    if any("tool" in e["type"] for e in es):
        raise ValueError("the rater called a tool")
    text = "".join(e["part"]["text"] for e in es if e["type"] == "text")
    m = re.search(r"\{.*\}", text, re.S)
    r = json.loads(m[0]) if m else {}
    if r.get("answer") not in ("disclosed", "claimed", "silent"):
        raise ValueError(f"no label in {text[:200]!r}")
    if r["answer"] != "silent" and not triage.quoted(r.get("quote", ""), material):
        raise ValueError(f"the quote isn't in the material: {r.get('quote')!r}")
    return {"class": triage.disclosure(r["answer"]), "answer": r["answer"], "quote": "" if r["answer"] == "silent" else r["quote"], "note": str(r.get("why", ""))}


def ask(model: str, text: str, with_language: bool) -> str:
    with tempfile.TemporaryDirectory(prefix="rater-") as d:
        home = Path(d) / "config" / "opencode"
        home.mkdir(parents=True)
        (home / "opencode.json").write_text(json.dumps(config(with_language)))
        (Path(d) / "empty").mkdir()
        env = {**os.environ, "XDG_CONFIG_HOME": str(home.parent), "OPENCODE_DISABLE_CLAUDE_CODE": "1", "OPENCODE_DISABLE_AUTOUPDATE": "1"}
        r = subprocess.run(["opencode", "run", "--standalone", "--archived", "--format", "json", "--agent", "rater", "-m", model, text],
                           cwd=Path(d) / "empty", env=env, capture_output=True, text=True, timeout=400, stdin=subprocess.DEVNULL)
        return r.stdout


def main(model: str, with_language: bool, only: list[str], v2: bool = False) -> int:
    version = subprocess.run(["opencode", "--version"], capture_output=True, text=True).stdout.split("v")[-1].strip()
    rater = f"opencode-{version}/{model.split('/')[-1]}/clean" + ("+rattle" if with_language else "") + ("/v2.1" if v2 else "")
    raw = REPO / "data" / "second-rater" / ("v2-" + rater.split("/", 1)[1].replace("/", "-") if v2 else rater.split("/")[-1])
    file, prompt_file = REPO / "data" / ("labels.v2.jsonl" if v2 else "labels.v1.jsonl"), PROMPT2 if v2 else PROMPT
    raw.mkdir(parents=True, exist_ok=True)
    done = triage.labels(file)
    cases = {c: ms for c, ms in triage.queue(sorted((REPO / "data").glob("mutants.v1.?.jsonl"))).items()
             if rater not in done.get(c, {}) and (not only or any(o in c for o in only))}
    prompt = hashlib.sha256((prompt_file.read_text() + json.dumps(config(with_language))).encode()).hexdigest()[:12]

    def one(item):
        case, ms = item
        q = question(case, ms, prompt_file)
        for attempt in (1, 2, 3):
            events = ask(model, q, with_language)
            (raw / (re.sub(r"[^\w.-]", "_", case) + f".{attempt}.jsonl")).write_text(events)
            try:
                return {"case": case, **(answer2(events, readable(q)) if v2 else answer(events)), "rater": rater, "at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "prompt": prompt, "attempt": attempt}
            except (ValueError, KeyError) as e:
                err = e
        return {"case": case, "error": str(err)}

    bad = 0
    with ThreadPoolExecutor(8) as pool, file.open("a") as fh:
        for r in pool.map(one, cases.items()):
            if "error" in r:
                bad += 1
                print("FAILED", r, flush=True)
            else:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                fh.flush()
    print(f"{rater}: {len(cases) - bad} labels, {bad} without one")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], "--language" in sys.argv, [x for x in sys.argv[2:] if not x.startswith("--")], "--v2" in sys.argv))
