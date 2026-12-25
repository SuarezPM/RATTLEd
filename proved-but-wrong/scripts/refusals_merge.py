"""One row for each refusal of the sample, from the rounds of `pbw.refusal_agents`: data/refusals.v1.jsonl.

    python scripts/refusals_merge.py FRESH ROUND...

A later round replaces the row of an earlier one. Every rule of the plan is asked again of the final certificate, and an
"allowed" counts only with its fresh build in FRESH: refused with the old proofs, and built with the new ones."""
import difflib
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from pbw import refusals  # noqa: E402

KEEP = ("entry", "mutant_id", "fn", "answer", "shown_by", "about", "goal", "input", "by", "rounds", "hand_written", "files", "test", "fresh")


def rows(p):
    return [json.loads(x) for x in Path(p).read_text().splitlines()]


def sources(entry):
    """The Rattle files of the project, from the copy that the agents' session made."""
    d = REPO.parent / "lab" / "scratch" / "pb-refusals" / ("ag-" + entry.split(":", 1)[1].split("@")[0]) / "src"
    text = "\n".join(p.read_text(errors="replace") for p in d.glob("**/*.rt"))
    assert text, d
    return text


def shorter(entry, fn, files):
    """An allowed change comes with whole proof files of the project. Keep the lines that are new, and not their text."""
    d = REPO.parent / "lab" / "scratch" / "pb-refusals" / ("ag-" + entry.split(":", 1)[1].split("@")[0]) / "src"
    out = {}
    for name, text in files.items():
        old = max((p.read_text(errors="replace") for p in d.glob("**/" + name)), key=lambda o: difflib.SequenceMatcher(None, o.split("\n"), text.split("\n"), autojunk=False).ratio(), default="")
        lines = list(difflib.unified_diff(old.split("\n"), text.split("\n"), n=0, lineterm=""))[2:]
        out[name] = "\n".join(x for x in lines if x[:1] != "-")
    return out


def main(fresh, *rounds):
    built = {r["mutant_id"]: r for r in rows(fresh)}
    step1 = {r["mutant_id"]: r for r in rows(REPO / "data" / "refusals.step1.jsonl")}
    unasked = {r["mutant_id"] for f in ("not-judged", "in-proofs") for r in rows(REPO / "data" / f"mutants.{f}.jsonl")}
    sample = json.loads((REPO / "data" / "refusals.sample.json").read_text())
    last = {}
    for f in rounds:
        last |= {r["mutant_id"]: r for r in rows(f) if r["answer"] != "not-judged"}
    out = []
    for s in sample:
        i = s["mutant_id"]
        if i in unasked:
            continue
        r = {**last[i], "hand_written": bool(step1[i].get("stripped"))}
        if r["answer"] == "forbidden":
            text = r["files"]["proofs/Forbidden.antt"]
            r["shown_by"] = "run" if r.get("way") == "run" else "goal"
            if r["shown_by"] == "goal":
                r["goal"] = r["goal"].removeprefix(r["fn"] + "-").removesuffix("-goal")
                assert not refusals.NOT_ASKED.search(r["goal"]), (i, r["goal"])
                assert not refusals.on_a_loop(text, sources(r["entry"])), i
            r["about"] = "contract" if r["shown_by"] == "run" or r["goal"].startswith("returns") else "language"
        if r["answer"] == "allowed":
            b = built[i]
            r["fresh"] = {"old proofs": b["old proofs"]["exit"], "new proofs": b["new proofs"]["exit"]}
            assert r["fresh"]["old proofs"] != 0, i  # refused again
            if r["fresh"]["new proofs"] != 0:  # the quick check took the proofs, and a build from nothing doesn't
                r["answer"] = "open"
            r["files"] = shorter(r["entry"], r["fn"], r["files"])
        out.append({k: r[k] for k in KEEP if r.get(k) is not None})
    assert len(out) == len(sample) - len({s["mutant_id"] for s in sample} & unasked)
    (REPO / "data" / "refusals.v1.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))
    print(len(out), Counter((r["answer"], r.get("shown_by"), r.get("about")) for r in out))


main(*sys.argv[1:])
