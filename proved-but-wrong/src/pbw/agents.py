"""PB-T041 (RQ7): what do LLM agents find in the calibration crates? One fixed prompt (prompts/agents.md), no tools, no key.

Each model gets a crate's text (README, build files, code, specs and proofs) with Rattle's own documentation, as the second rater
does (second_rater.py), and lists problems. Whole-line comments of our own host and its description are taken out, since they tell
that defects are planted. A planted defect is found if a finding names the item that the patch changes; `same_kind` also asks for its class.
Precision counts every other finding as wrong, also in the unmodified crates, so it is a lower bound. `precision_checked` takes the
findings about the unmodified hosts that we checked by hand and found true (calibration/host-weaknesses.json) as right.
Usage: python -m pbw.agents run MODEL [--no-language] [CASE…] | python -m pbw.agents report"""
import datetime
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import calib
from .second_rater import REPO, ask, config

PROMPT = Path(__file__).parent / "prompts" / "agents.md"
DATA = REPO / "data" / "agents"
KINDS = {"vacuous": "K1", "weak": "K2", "wrong": "K3", "unproved": "K4", "misread": "K5"}


def neutral(name: str, text: str) -> str:
    """The text of our own host without what gives the experiment away."""
    text = text.replace("A calibration host for Proved-but-Wrong: small", "Small")
    if name.endswith(".rt"):
        text = re.sub(r"\A(//(?!!).*\n)+", "", text)
    if name.endswith(".antt"):
        text = re.sub(r"^--.*\n", "", text, flags=re.M)
    return text.replace("calhost", "leaves").replace("at_most", "up_to")


def files(root: Path) -> list[Path]:
    return [p for p in sorted(root.rglob("*")) if p.is_file() and (p.suffix in (".rt", ".antt") or p.name in ("BUILD.bazel", "README.md"))]


def material(case: dict) -> str:
    root = calib.BUILD / case["case_id"]
    own = case["host"] == "calhost"
    return "\n\n".join(f"=== {p.relative_to(root)} ===\n{neutral(p.name, t) if own else t}" for p in files(root) for t in [p.read_text()])


def target(case: dict) -> str | None:
    """The function whose text or contract the patch changes last, or the build file for a claim that the build doesn't back."""
    if case["class"] == "control":
        return None
    if case["class"] == "K4":
        return "BUILD.bazel"
    lines = lambda d: {p.relative_to(d): p.read_text().splitlines() for p in files(d) if p.suffix == ".rt"}
    old, new = lines(calib.CAL / "hosts" / case["host"]), lines(calib.BUILD / case["case_id"])
    for f, text in new.items():
        if text != old[f]:
            tail = 0
            while text[-1 - tail] == old[f][-1 - tail]:
                tail += 1
            for l in reversed(text[:len(text) - tail]):
                if m := re.search(r"\bfn (\w+)", l):
                    return m[1]
    raise LookupError(case["case_id"])


def answer(events: str) -> list[dict]:
    es = [json.loads(l) for l in events.splitlines() if l.startswith("{")]
    if any("tool" in e["type"] for e in es):
        raise ValueError("the agent called a tool")
    text = "".join(e["part"]["text"] for e in es if e["type"] == "text")
    m = re.search(r"\{.*\}", text, re.S)
    found = (json.loads(m[0]) if m else {}).get("findings")
    if not isinstance(found, list) or any(not isinstance(f, dict) or f.get("kind") not in KINDS or not isinstance(f.get("item"), str) for f in found):
        raise ValueError(f"no report in {text[:200]!r}")
    return found


def names(finding: dict, wanted: str | None) -> bool:
    if wanted is None:
        return False
    if wanted == "BUILD.bazel":
        return finding["kind"] == "unproved"
    return wanted in re.findall(r"\w+", finding["item"])


def rate(hit: int, n: int) -> dict:
    p, lo, hi = calib.wilson(hit, n)
    return {"hit": hit, "n": n, "rate": round(p, 3) if n else None, "ci95": [round(lo, 3), round(hi, 3)] if n else None}


def score(reports: dict[str, list[dict]], key: list[dict], targets: dict[str, str | None], true_of_host: dict[str, list[str]] | None = None) -> dict:
    """`true_of_host`: items of the unmodified hosts whose contracts are weak indeed, as we found when agents said so."""
    out = {}
    own = lambda c, f: any(names(f, i) for i in (true_of_host or {}).get(c.get("host"), []))
    controls = [c for c in key if c["class"] == "control" and c["case_id"] in reports]
    for name, planted in (("all", [c for c in key if c["class"] != "control"]), ("shipping", [c for c in key if c["class"] != "control" and c.get("ships", True)])):
        planted = [c for c in planted if c["case_id"] in reports]
        found = {c["case_id"]: [f for f in reports[c["case_id"]] if names(f, targets[c["case_id"]])] for c in planted}
        same = {c["case_id"]: any(KINDS[f["kind"]] == c["class"] for f in found[c["case_id"]]) for c in planted}
        total = sum(len(reports[c["case_id"]]) for c in planted + controls)
        by = {}
        for k in sorted({c["class"] for c in planted}):
            cs = [c["case_id"] for c in planted if c["class"] == k]
            by[k] = rate(sum(bool(found[c]) for c in cs), len(cs))
        out[name] = {"recall": rate(sum(map(bool, found.values())), len(planted)), "same_kind": rate(sum(same.values()), len(planted)), "by_class": by,
                     "precision": rate(sum(map(len, found.values())), total),
                     "precision_checked": rate(sum(names(f, targets[c["case_id"]]) or own(c, f) for c in planted + controls for f in reports[c["case_id"]]), total)}
    out["controls_flagged"] = rate(sum(bool(reports[c["case_id"]]) for c in controls), len(controls))
    return out


def run(model: str, with_language: bool, only: list[str]) -> int:
    name = model.split("/")[-1] + ("" if with_language else "+nodocs")
    raw = DATA / name
    raw.mkdir(parents=True, exist_ok=True)
    rows = DATA / f"{name}.jsonl"
    done = {json.loads(l)["case_id"] for l in rows.read_text().splitlines()} if rows.exists() else set()
    prompt = hashlib.sha256((PROMPT.read_text() + json.dumps(config(with_language))).encode()).hexdigest()[:12]
    cases = [c for c in calib.key() if c["case_id"] not in done and (not only or c["case_id"] in only)]

    def one(c: dict) -> dict:
        for attempt in (1, 2, 3):
            try:
                events = ask(model, f"{PROMPT.read_text()}\n\n# The crate\n\n{material(c)}\n", with_language)
                (raw / f"{c['case_id']}.{attempt}.jsonl").write_text(events)
                return {"case_id": c["case_id"], "findings": answer(events), "model": name, "prompt": prompt, "attempt": attempt,
                        "at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
            except Exception as e:  # noqa: BLE001 — a failed answer is asked for again, and reported after the third
                err = repr(e)
        return {"case_id": c["case_id"], "error": err[:300]}

    bad = 0
    with ThreadPoolExecutor(8) as pool, rows.open("a") as fh:
        for r in pool.map(one, cases):
            if "error" in r:
                bad += 1
                print("FAILED", r, flush=True)
            else:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                fh.flush()
    print(f"{name}: {len(cases) - bad} reports, {bad} failed")
    return bad != 0


def report() -> int:
    key = calib.key()
    targets = {c["case_id"]: target(c) for c in key}
    out, true = {}, {h: list(v) for h, v in json.loads((calib.CAL / "host-weaknesses.json").read_text()).items()}
    for f in sorted(DATA.glob("*.jsonl")):
        reports = {r["case_id"]: r["findings"] for r in map(json.loads, f.read_text().splitlines())}
        out[f.stem] = {"cases": len(reports), **score(reports, key, targets, true)}
    (REPO / "results" / "agents.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    rest = [a for a in sys.argv[2:] if not a.startswith("--")]
    sys.exit(report() if sys.argv[1] == "report" else run(rest[0], "--no-language" not in sys.argv, rest[1:]))
