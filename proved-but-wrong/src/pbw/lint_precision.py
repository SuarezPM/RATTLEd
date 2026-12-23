"""PB-T046 (RQ6): how often is a lint hit right? A seeded sample of at most 20 hits for each detector, judged by two models through OpenCode.

Usage: python -m pbw.lint_precision rate MODEL | python -m pbw.lint_precision report
The sample and the prompt are the same for both. `precision` counts the hits that both call `misleads`; `present` those that neither calls `absent`.
Hits in fixtures, demos and exercises are kept apart: other people wrote those to be found."""
import datetime
import json
import random
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .calib import wilson
from .second_rater import REPO, LAB, ask

PROMPT = Path(__file__).parent / "prompts" / "lint.md"
DATA = REPO / "data" / "lint-raters"
CATALOGUE = REPO.parents[1] / "sdd" / "specs" / "001-proved-but-wrong" / "research.md"
ANSWERS = ("misleads", "harmless", "absent", "unclear")
STAGED = re.compile(r"fixtures?/|(?:^|/)demos?/|exercises/|footgun|lint_demo|solutions/")


def sample(per: int = 20, seed: int = 20261223) -> list[dict]:
    by = defaultdict(list)
    for o in map(json.loads, (REPO / "data" / "observations.v1.jsonl").read_text().splitlines()):
        if o["technique"] == "lint":
            by[o["result"]["detector"]].append(o)
    rng = random.Random(seed)
    return [o for d in sorted(by) for o in (rng.sample(by[d], per) if len(by[d]) > per else by[d])]


def meaning(detector: str) -> str:
    row = next(l for l in CATALOGUE.read_text().splitlines() if l.startswith(f"| {detector} |"))
    return row.split("|")[2].strip()


def question(o: dict) -> str:
    root = LAB / "corpus" / "checkouts" / o["entry"].removeprefix("ce:").replace("@", "_")
    t, r = o["target"], o["result"]
    lines = (root / t["file"]).read_text(errors="replace").splitlines()
    a, b = (0, 200) if t["file"].endswith(".md") else (max(0, t["line_start"] - 41), t["line_end"] + 40)
    code = "\n".join(f"{i + 1:4} {l}" for i, l in enumerate(lines[a:b], a))
    build = ""
    if r["detector"] == "D28":
        build = "\n\n" + "\n\n".join(f"=== {p.relative_to(root)} ===\n{p.read_text(errors='replace')[:6000]}" for p in sorted(root.rglob("BUILD.bazel"))[:6])
    return (f"{PROMPT.read_text()}\n\n# What this detector looks for\n\n{meaning(r['detector'])}\n\n# The hit\n\n{t['file']}, lines {t['line_start']} to {t['line_end']}, in `{t['item_path']}`: {r['snippet']}\n\n"
            f"# {t['file']}\n\n```\n{code}\n```{build}\n")


def answer(events: str) -> dict:
    es = [json.loads(l) for l in events.splitlines() if l.startswith("{")]
    if any("tool" in e["type"] for e in es):
        raise ValueError("the rater called a tool")
    m = re.search(r"\{.*\}", "".join(e["part"]["text"] for e in es if e["type"] == "text"), re.S)
    r = json.loads(m[0]) if m else {}
    if r.get("answer") not in ANSWERS:
        raise ValueError(f"no answer in {events[-200:]!r}")
    return {"answer": r["answer"], "why": str(r.get("why", ""))}


def rate(model: str) -> int:
    DATA.mkdir(parents=True, exist_ok=True)
    out = DATA / f"{model.split('/')[-1]}.jsonl"
    done = {json.loads(l)["obs_id"] for l in out.read_text().splitlines()} if out.exists() else set()

    def one(o: dict) -> dict:
        err = None
        for attempt in (1, 2, 3):
            try:
                return {"obs_id": o["obs_id"], "detector": o["result"]["detector"], **answer(ask(model, question(o), True)), "attempt": attempt,
                        "at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
            except Exception as e:  # noqa: BLE001 — asked again, and reported after the third
                err = repr(e)[:300]
        return {"obs_id": o["obs_id"], "error": err}

    bad = 0
    with ThreadPoolExecutor(6) as pool, out.open("a") as fh:
        for r in pool.map(one, [o for o in sample() if o["obs_id"] not in done]):
            if "error" in r:
                bad += 1
                print("FAILED", r, flush=True)
            else:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                fh.flush()
    print(f"{model}: {bad} without an answer")
    return bad != 0


def summary(cases: list[dict], by: dict[str, dict[str, str]]) -> dict:
    """`by` is {rater: {obs_id: answer}}."""
    def count(os: list[dict]) -> dict:
        given = [[a[o["obs_id"]] for a in by.values()] for o in os if all(o["obs_id"] in a for a in by.values())]
        both = sum(all(x == "misleads" for x in g) for g in given)
        some = sum(any(x == "misleads" for x in g) for g in given)
        p, lo, hi = wilson(both, len(given))
        return {"hit": both, "n": len(given), "either": some, "present": sum("absent" not in g for g in given), "agree": sum(len(set(g)) == 1 for g in given), "ci95": [round(lo, 3), round(hi, 3)] if given else None}
    staged = lambda o: bool(STAGED.search(o["target"]["file"]))
    ds = sorted({o["result"]["detector"] for o in cases})
    return {"by_detector": {d: count([o for o in cases if o["result"]["detector"] == d]) for d in ds}, "all": count(cases),
            "staged": count([o for o in cases if staged(o)]), "in the wild": count([o for o in cases if not staged(o)]),
            "answers": {r: dict(Counter(a.values())) for r, a in by.items()}}


def report() -> int:
    by = {f.stem: {r["obs_id"]: r["answer"] for r in map(json.loads, f.read_text().splitlines())} for f in sorted(DATA.glob("*.jsonl"))}
    s = summary(sample(), by)
    (REPO / "results" / "lint-precision.json").write_text(json.dumps(s, indent=1) + "\n")
    print(json.dumps(s, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(report() if sys.argv[1] == "report" else rate(sys.argv[2]))
