"""PB-T042, PB-T043: labels of the functions whose surviving mutants fail the crate's own tests, agreement of two raters,
and the defects (confirmed specification faults) that follow, each with its Finding.

A case is ENTRY#GOAL. data/labels.v1.jsonl has one line a label: {case, class (K1..K5 | none), rater, at, note, finding_id?}.
Of one rater's labels of a case the last counts, and those of the rater `adjudicated` settle a disagreement."""
import json
import re
from collections import Counter
from pathlib import Path

CLASSES = ("K1", "K2", "K3", "K4", "K5", "none")
SETTLED = "adjudicated"
LISTED = ("deduped", "known", "new", "drafted", "approved", "filed", "acknowledged", "fixed", "wontfix", "duplicate")  # a Finding's states from `deduped` on


def _rows(f: Path) -> list[dict]:
    return [json.loads(l) for l in Path(f).read_text().splitlines() if l.strip()] if Path(f).exists() else []


def queue(sweeps: list[Path]) -> dict[str, list[dict]]:
    """The cases, from mutant sweeps in order: as in `report.mutation`, an entry's last run with rows counts."""
    latest = {r["entry"]: r["rows"] for f in sweeps for r in _rows(f) if r.get("rows")}
    out: dict[str, list[dict]] = {}
    for entry, rows in sorted(latest.items()):
        for x in rows:
            if x["status"] == "survived" and x.get("tests") == "fail":
                out.setdefault(f"{entry}#{x['goal']}", []).append({k: x[k] for k in ("mutant_id", "op", "line", "original", "replacement")})
    return out


def labels(f: Path) -> dict[str, dict[str, dict]]:
    """case → rater → that rater's last label."""
    out: dict[str, dict[str, dict]] = {}
    for r in _rows(f):
        if r["class"] not in CLASSES:
            raise ValueError(f"{r['case']}: no class {r['class']}")
        out.setdefault(r["case"], {})[r["rater"]] = r
    return out


def kappa(ls: dict[str, dict[str, dict]], a: str, b: str, field: str = "class") -> dict:
    """Cohen's κ of two raters on the cases that both labelled, by class or another field; None if there are none, or if chance alone would agree."""
    both = [(r[a][field], r[b][field]) for r in ls.values() if a in r and b in r]
    n = len(both)
    if not n:
        return {"n": 0, "agree": 0, "kappa": None}
    agree = sum(x == y for x, y in both)
    ca, cb = Counter(x for x, _ in both), Counter(y for _, y in both)
    chance = sum(ca[k] * cb[k] for k in ca) / n**2
    return {"n": n, "agree": agree, "kappa": None if chance == 1 else round((agree / n - chance) / (1 - chance), 3)}


def ac1(ls: dict[str, dict[str, dict]], a: str, b: str, field: str = "class") -> float | None:
    """Gwet's AC1 for two values. κ is unstable when nearly all cases have one label, so both are reported."""
    both = [(r[a][field], r[b][field]) for r in ls.values() if a in r and b in r]
    if not both:
        return None
    n, ks = len(both), {x for p in both for x in p}
    share = {k: sum((x == k) + (y == k) for x, y in both) / (2 * n) for k in ks}
    q = max(len(ks), 2)
    chance = sum(p * (1 - p) for p in share.values()) / (q - 1)
    agree = sum(x == y for x, y in both) / n
    return round((agree - chance) / (1 - chance), 3)


def fleiss(ls: dict[str, dict[str, dict]], raters: list[str], field: str = "class") -> float | None:
    """Fleiss' κ of several raters on the cases that all of them labelled."""
    rows = [Counter(by[r][field] for r in raters) for by in ls.values() if all(r in by for r in raters)]
    n, k = len(rows), len(raters)
    if not n:
        return None
    total = sum(rows, Counter())
    agree = sum((sum(c * c for c in row.values()) - k) / (k * (k - 1)) for row in rows) / n
    chance = sum((c / (n * k)) ** 2 for c in total.values())
    return None if chance == 1 else round((agree - chance) / (1 - chance), 3)


def final(ls: dict[str, dict[str, dict]], raters: list[str]) -> dict[str, dict]:
    """The majority's label of each case, the first rater's note first, and how many shared it. An odd number of raters."""
    out = {}
    for case, by in ls.items():
        n = Counter(by[r]["class"] for r in raters)
        cls, votes = n.most_common(1)[0]
        out[case] = {**next(by[r] for r in raters if by[r]["class"] == cls), "votes": f"{votes}/{len(raters)}"}
    return out


def round2(label_file: Path, first_round: Path, findings: Path, raters: list[str], out: Path) -> tuple[dict, list[dict]]:
    """Round 2's agreement, and its defects with the Findings that round 1 gave the same cases."""
    ls = labels(label_file)
    fin = final(ls, raters)
    ids = {c: by["agent-1"].get("finding_id") for c, by in labels(first_round).items()}
    rows = []
    for case, l in sorted(fin.items()):
        if l["class"] == "none":
            continue
        f = findings / f"{ids.get(case)}.json"
        if not ids.get(case) or not f.exists() or (finding := json.loads(f.read_text()))["state"] not in LISTED:
            raise ValueError(f"{case} is a defect without a deduplicated Finding")
        entry, _, goal = case.partition("#")
        rows.append({"defect_id": f"PB-D-{len(rows) + 1}", "class": l["class"], "entry": entry, "item": goal, "finding_id": ids[case], "severity": finding["severity"],
                     "status": finding["state"], "votes": l["votes"], "quote": l["quote"]})
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    pairs = {f"{a} / {b}": {**kappa(ls, a, b), "ac1": ac1(ls, a, b)} for i, a in enumerate(raters) for b in raters[i + 1:]}
    return {"cases": len(fin), "raters": raters, "fleiss": fleiss(ls, raters), "pairs": pairs, "unanimous": sum(l["votes"] == f"{len(raters)}/{len(raters)}" for l in fin.values()),
            "defects": len(rows), "settled_by_majority": {c: l["class"] for c, l in fin.items() if l["votes"] != f"{len(raters)}/{len(raters)}"}}, rows


def quoted(quote: str, text: str, least: int = 5) -> bool:
    """Whether the text has these words in this order. Line breaks and comment marks between them don't count."""
    plain = lambda t: " ".join(re.sub(r"(?m)^\s*(//[/!]?|>)\s?", " ", t).split())
    return len(quote.split()) >= least and plain(quote) in plain(text)


def disclosure(answer: str) -> str:
    """Round 2: a contract that the tests exceed is a defect unless the documents say so."""
    return "none" if answer == "disclosed" else "K2"


def merged(ls: dict[str, dict[str, dict]]) -> tuple[dict[str, dict], list[str]]:
    """(case → the label that counts, the cases whose raters disagree and that nobody has settled)."""
    out, open_ = {}, []
    for case, by in sorted(ls.items()):
        if SETTLED in by:
            out[case] = by[SETTLED]
        elif len({r["class"] for r in by.values()}) == 1:
            out[case] = next(iter(by.values()))
        else:
            open_.append(case)
    return out, open_


def report(sweeps: list[Path], label_file: Path) -> dict:
    q, ls = queue(sweeps), labels(label_file)
    m, open_ = merged(ls)
    raters = sorted({r for by in ls.values() for r in by} - {SETTLED})
    double = sum(len(set(by) - {SETTLED}) >= 2 for by in ls.values())
    return {"cases": len(q), "mutants": sum(map(len, q.values())), "labelled": sum(c in m for c in q), "unlabelled": [c for c in q if c not in ls],
            "disagree": open_, "classes": dict(Counter(m[c]["class"] for c in q if c in m)), "raters": raters, "double_share": round(double / len(q), 3) if q else 0,
            "kappa": {f"{a}/{b}": kappa(ls, a, b) for i, a in enumerate(raters) for b in raters[i + 1:]}}


def defects(label_file: Path, findings: Path, out: Path) -> list[dict]:
    """One defect for each case with a class. Its Finding has to exist and be deduplicated (PB-SC-006)."""
    rows = []
    m, open_ = merged(labels(label_file))
    if open_:
        raise ValueError(f"unsettled: {open_}")
    for case, l in m.items():
        if l["class"] == "none":
            continue
        fid = l.get("finding_id")
        f = findings / f"{fid}.json"
        if not fid or not f.exists():
            raise ValueError(f"{case} is a {l['class']} and has no Finding")
        finding = json.loads(f.read_text())
        if finding["state"] not in LISTED:
            raise ValueError(f"{fid} is only {finding['state']}")
        entry, _, goal = case.partition("#")
        rows.append({"defect_id": f"PB-D-{len(rows) + 1}", "class": l["class"], "entry": entry, "item": goal, "finding_id": fid,
                     "severity": finding["severity"], "status": finding["state"]})
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return rows
