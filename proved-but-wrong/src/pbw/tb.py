"""PB-T038: what each project's documents claim (PB-FR-009), extracted by two models, and a first map to what its proofs cover.

Usage: python -m pbw.tb extract MODEL [ENTRY-SUBSTRING…] | merge | cover | reread | rate MODEL [ENTRY-SUBSTRING…] | focus MODEL | agree
`extract` asks one model through OpenCode (see second_rater.ask: no tools, no user settings, temperature 0) with the stored
prompt, and keeps the raw answers in data/claims/. A quote that isn't in the documents is dropped and counted, never repaired.
`merge` joins the two models' lists by overlap of their quotes. `cover` maps each claim of a project that builds as proved."""
import collections
import datetime
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rattle_lab.paths import DATA as LAB

from . import triage
from .second_rater import REPO, ask, config, documents

PROMPT = Path(__file__).parent / "prompts" / "claims.md"
OUT = REPO / "data" / "claims"
KINDS = ("safety", "functional", "totality", "no-panic", "io", "performance", "other")
BASES = ("proved", "tested", "stated")


def checkout(entry: str) -> Path:
    return LAB / "corpus" / "checkouts" / entry.removeprefix("ce:").replace("@", "_")


def entries() -> list[str]:
    return [json.loads(x)["id"] for x in (REPO / "data" / "index.v1.jsonl").read_text().splitlines()]


def read(events: str, material: str) -> dict:
    """The claims in OpenCode's events. A tool call or a broken object is an error; a claim whose quote isn't there is dropped."""
    es = [json.loads(x) for x in events.splitlines() if x.startswith("{")]
    if any("tool" in e["type"] for e in es):
        raise ValueError("the model called a tool")
    text = "".join(e["part"]["text"] for e in es if e["type"] == "text")
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"no object in {text[:200]!r}")
    r = json.loads(m[0])
    if not isinstance(r.get("claims"), list) or not isinstance(r.get("limits"), list):
        raise ValueError("no lists")
    good, dropped = [], []
    for c in r["claims"]:
        fine = isinstance(c, dict) and c.get("kind") in KINDS and c.get("basis") in BASES and isinstance(c.get("quote"), str) and triage.quoted(c["quote"], material, 2)
        (good if fine else dropped).append({k: c.get(k) for k in ("quote", "kind", "basis", "about")} if isinstance(c, dict) else c)
    limits = [q for q in r["limits"] if isinstance(q, str) and triage.quoted(q, material, 2)]
    return {"claims": good, "limits": limits, "dropped": dropped, "dropped_limits": len(r["limits"]) - len(limits)}


def extract(model: str, only: list[str]) -> int:
    name = model.split("/")[-1]
    (OUT / name).mkdir(parents=True, exist_ok=True)
    prompt = hashlib.sha256((PROMPT.read_text() + json.dumps(config(False))).encode()).hexdigest()[:12]
    todo = [e for e in entries() if (not only or any(o in e for o in only)) and not (OUT / name / f"{checkout(e).name}.json").exists()]

    def one(entry: str) -> str | None:
        docs = documents(checkout(entry))
        if len(docs.encode()) > 120_000:  # one argument of a program can't have more than 128 KiB
            docs = documents(checkout(entry), 90_000)
        err = None
        for attempt in (1, 2, 3):
            try:
                events = ask(model, f"{PROMPT.read_text()}\n\n# The project's documents\n\n{docs}\n", False)
                (OUT / name / f"{checkout(entry).name}.{attempt}.raw.jsonl").write_text(events)
                r = read(events, docs)
            except Exception as e:  # a time-out, a broken object: ask again
                err = f"{type(e).__name__}: {str(e)[:200]}"
                continue
            r = {"entry": entry, "model": model, "prompt": prompt, "attempt": attempt, "at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "characters": len(docs), **r}
            (OUT / name / f"{checkout(entry).name}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
            return None
        print("FAILED", entry, err, flush=True)
        return entry

    with ThreadPoolExecutor(8) as pool:
        bad = [x for x in pool.map(one, todo) if x]
    print(f"{name}: {len(todo) - len(bad)} of {len(todo)} entries, {len(bad)} failed")
    return bool(bad)


def reread() -> int:
    """Reads the stored answers again, for a change in `read` that needs no new question."""
    for f in OUT.glob("*/*.json"):
        r = json.loads(f.read_text())
        r |= read(f.with_name(f"{f.stem}.{r['attempt']}.raw.jsonl").read_text(), documents(checkout(r["entry"])))  # the whole text, which has what was asked about
        f.write_text(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


def words(q: str) -> list[str]:
    return re.findall(r"\w+", q.lower())


def same(a: str, b: str) -> bool:
    """Two quotes make one claim if one has most of the shorter one's words in a row."""
    a, b = sorted((words(a), words(b)), key=len)
    if not a:
        return False
    best, row = 0, [0] * (len(b) + 1)
    for x in a:
        row = [0] + [row[j] + 1 if x == y else 0 for j, y in enumerate(b)]
        best = max(best, *row)
    return best >= 0.6 * len(a)


def joined(lists: dict[str, list[dict]]) -> list[dict]:
    out: list[dict] = []
    for model, claims in lists.items():
        for c in claims:
            hit = next((o for o in out if model not in o["by"] and any(same(c["quote"], b["quote"]) for b in o["by"].values())), None)
            if hit is None:
                out.append({"by": {model: c}})
            else:
                hit["by"][model] = c
    return out


def merge() -> int:
    rows, n = [], collections.Counter()
    models = sorted(p.name for p in OUT.iterdir() if p.is_dir())
    for e in entries():
        files = {m: OUT / m / f"{checkout(e).name}.json" for m in models}
        if not all(f.exists() for f in files.values()):
            n["entries without both"] += 1
            continue
        got = {m: json.loads(f.read_text()) for m, f in files.items()}
        limits = sorted({q for g in got.values() for q in g["limits"]})
        for k, j in enumerate(joined({m: g["claims"] for m, g in got.items()})):
            by = j["by"]
            n["both" if len(by) == len(models) else f"only {next(iter(by))}"] += 1
            if len(by) == len(models):
                n["same kind"] += len({c["kind"] for c in by.values()}) == 1
                n["same basis"] += len({c["basis"] for c in by.values()}) == 1
            rows.append({"claim": f"{e}#c{k}", "entry": e, "by": by})
        rows.append({"entry": e, "limits": limits})
    (REPO / "data" / "claims.v1.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(json.dumps({"models": models, "claims": sum("claim" in r for r in rows), **n}, indent=1))
    return 0


def with_crate_marks(functions: list[dict], root: Path) -> list[dict]:
    """`#![total]` or `#![never_panics]` at the top of a crate marks each function below its folder."""
    marks: dict[Path, set[str]] = {}
    for f in [*root.glob("**/lib.rt"), *root.glob("**/main.rt")]:
        found = set(re.findall(r"(?m)^\s*#!\[(total|never_panics)\b", f.read_text(errors="replace")))
        if found:
            marks.setdefault(f.parent, set()).update(found)
    return [f | {"marks": sorted({*f.get("marks", []), *(m for d, ms in marks.items() if d in (root / f["file"]).parents for m in ms)})} for f in functions]


def coverage(kind: str, about: str, functions: list[dict], audit: dict) -> tuple[str, str]:
    """(yes, partial or no, why), from counts alone. A functional `yes` says only that a contract is there; raters judge what it says."""
    gaps = [f"{audit[k] if isinstance(audit[k], int) else len(audit[k])} {k}" for k in ("proved_false_targets", "unproved_modules", "axioms", "foreign_imports", "holes") if audit.get(k)]
    public = [f for f in functions if "pub" in f.get("qualifiers", [])]
    named = [f for f in functions if about and f["name"] in re.findall(r"\w+", about)]
    of = named or public
    if kind == "performance":
        return "no", "no verdict covers speed or size"
    if kind == "safety":
        return ("partial", "; ".join(gaps)) if gaps else ("yes", "every target is proved")
    if kind in ("totality", "no-panic"):
        marks = {"totality": {"total"}, "no-panic": {"total", "never_panics"}}[kind]
        k = sum(bool(marks & set(f.get("marks", []))) for f in of)
        return ("yes" if of and k == len(of) else "partial" if k else "no"), f"{k} of {len(of)} {'named' if named else 'public'} functions are marked"
    k = sum(any(c["kind"] == "ensures" for c in f.get("clauses", [])) for f in of)
    return ("yes" if of and k == len(of) else "partial" if k else "no"), f"{k} of {len(of)} {'named' if named else 'public'} functions have an ensures clause"


def cover() -> int:
    manifest = {(r := json.loads(x))["id"]: r for x in (LAB / "corpus" / "manifest.v1.jsonl").read_text().splitlines()}
    index = {(r := json.loads(x))["id"]: [f for f in r["functions"] if "name" in f] for x in (REPO / "data" / "index.v1.jsonl").read_text().splitlines()}
    derived = {(r := json.loads(x))["id"]: r["derived_audit"] for x in (REPO / "data" / "derived.v1.jsonl").read_text().splitlines()}
    rows, n, marked = [], collections.Counter(), {}
    for x in (REPO / "data" / "claims.v1.jsonl").read_text().splitlines():
        r = json.loads(x)
        if "claim" not in r or manifest.get(r["entry"], {}).get("build_status") != "proved":
            continue
        c = next(iter(r["by"].values()))
        if r["entry"] not in marked:
            marked[r["entry"]] = with_crate_marks(index[r["entry"]], checkout(r["entry"]))
        covered, why = coverage(c["kind"], str(c["about"]), marked[r["entry"]], derived[r["entry"]])
        rows.append({"claim": r["claim"], "entry": r["entry"], "quote": c["quote"], "kind": c["kind"], "basis": c["basis"], "about": c["about"], "models": len(r["by"]), "covered": covered, "why": why})
        n[c["basis"], c["kind"], covered] += 1
    (REPO / "data" / "coverage.v1.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    for k, v in sorted(n.items()):
        print(v, *k)
    return 0


def counted() -> list[dict]:
    """The claims that the analysis uses: both models gave them, their basis is `proved`, and the project builds as proved."""
    rows = [json.loads(x) for x in (REPO / "data" / "coverage.v1.jsonl").read_text().splitlines()]
    return [r for r in rows if r["models"] == 2 and r["basis"] == "proved"]


def ghosts(text: str) -> list[str]:
    """Each `ghost` item of a source file, whole: a type's invariant, a trait's law, what an impl says of its methods."""
    out = []
    for m in re.finditer(r"(?m)^[ \t]*ghost\b(?!\s*\{\s*(?:from|use)\b)", text):
        depth, end = 0, m.end()
        while end < len(text) and not (depth == 0 and text[end] in ",;\n"):
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
            if depth == 0 and text[end - 1] == "}":
                break
        out.append(" ".join(text[m.start():end].split()))
    return out


def theorems(text: str) -> list[str]:
    """The statements that an AnTT file exports: `pub name : type`, up to the clause that proves it."""
    return [" ".join(m[1].split()) for m in re.finditer(r"(?m)^(?:abbrev |unfoldable )?pub (\S+(?: \{[^}\n]*\})? :(?:.*)(?:\n[ \t]+.*)*)", text)]


def within(items: list[tuple[str, str]], named: set[str], room: int) -> tuple[str, int]:
    """`file: item` lines up to a size, those with a named word first, and how many are left out."""
    out, left = [], 0
    for file, item in sorted(items, key=lambda x: (not named & set(re.findall(r"\w+", x[1])), len(x[1]))):
        t = f"{file}: {item}"
        if len(t.encode()) <= room:
            out.append(t)
            room -= len(t.encode())
        else:
            left += 1
    return "\n".join(out) or "none", left


def material(entry: str, claims: list[dict]) -> str:
    """What the proofs of a project state, within a size that a model can take: named functions first, and what is left out is said."""
    root = checkout(entry)
    index = next(r for x in (REPO / "data" / "index.v1.jsonl").read_text().splitlines() if (r := json.loads(x))["id"] == entry)
    audit = next(r for x in (REPO / "data" / "derived.v1.jsonl").read_text().splitlines() if (r := json.loads(x))["id"] == entry)["derived_audit"]
    named = set(re.findall(r"\w+", " ".join(f"{c['about']} {c['quote']}" for c in claims)))
    functions = [f for f in index["functions"] if "name" in f]
    said = sorted((f for f in functions if f.get("clauses") or f.get("marks")), key=lambda f: (f["name"] not in named, f["file"], f["line_start"]))
    parts, size, left = [], 0, 0
    for f in said:
        t = f"{f['file']}: {' '.join('#[' + m + ']' for m in f['marks'])} fn {f['item_path']}({f['params']}) -> {f['ret']}\n" + "".join(f"    {c['kind']} {c['name'] or ''} {{ {c['text']} }}\n" for c in f["clauses"])
        if size + len(t) > 45_000:
            left += 1
            continue
        parts.append(t)
        size += len(t)
    crate = [f"{p.relative_to(root)}: {m}" for p in sorted([*root.glob("**/lib.rt"), *root.glob("**/main.rt")]) for m in re.findall(r"(?m)^\s*#!\[(?:total|never_panics)\b.*", p.read_text(errors="replace"))]
    gaps = {k: audit[k] for k in ("proved_false_targets", "unproved_modules", "axioms", "foreign_imports", "holes") if audit.get(k)}
    limits = next(r["limits"] for x in (REPO / "data" / "claims.v1.jsonl").read_text().splitlines() if (r := json.loads(x))["entry"] == entry and "limits" in r)
    unread = {f["file"] for f in index["functions"] if "name" not in f}
    ghost, no_ghost = within([(str(p.relative_to(root)), g) for p in sorted(root.glob("**/*.rt")) for g in ghosts(p.read_text(errors="replace"))], named, 12_000)
    stated, not_stated = within([(str(p.relative_to(root)), t) for p in sorted(root.glob("**/*.antt")) if "/specs/" not in str(p) for t in theorems(p.read_text(errors="replace"))], named, 20_000)
    specs, room, out = [], 40_000, 0
    for p in sorted(root.glob("**/specs/**/*.antt"), key=lambda p: (p.stem not in named, len(p.read_text(errors="replace")))):
        t = p.read_text(errors="replace")
        if len(t.encode()) <= room:
            specs.append(f"=== {p.relative_to(root)} ===\n{t}")
            room -= len(t.encode())
        else:
            out += 1
    return (f"## Contracts\n\n{len(functions)} functions, {len(functions) - len(said)} of them with no contract and no mark of their own, {left} left out here for lack of room."
            + (f" The contracts of {', '.join(sorted(unread))} couldn't be read." if unread else "") + "\n\n" + "".join(parts)
            + f"\n## Invariants of types and laws of traits ({no_ghost} left out for lack of room)\n\n{ghost}\n\n## Theorems that the proofs state apart from contracts ({not_stated} left out for lack of room)\n\n{stated}\n"
            + "\n## Marks on whole crates\n\n" + ("\n".join(crate) or "none") + "\n\n## Gaps\n\n" + (json.dumps(gaps, ensure_ascii=False) if gaps else "none")
            + "\n\n## The documents' own limits\n\n" + ("\n".join(f"- {' '.join(q.split())}" for q in limits)[:12_000] or "none") + f"\n\n## Specifications ({out} files left out for lack of room)\n\n" + "\n\n".join(specs))


def answers(events: str, ids: list[str]) -> list[dict]:
    es = [json.loads(x) for x in events.splitlines() if x.startswith("{")]
    if any("tool" in e["type"] for e in es):
        raise ValueError("the model called a tool")
    text = "".join(e["part"]["text"] for e in es if e["type"] == "text")
    m = re.search(r"\{.*\}", text, re.S)
    got = json.loads(m[0]).get("answers") if m else None
    if not isinstance(got, list) or [a.get("claim") for a in got] != ids or any(a.get("covered") not in ("yes", "partial", "no", "unclear") for a in got):
        raise ValueError(f"not one answer for each claim: {text[:200]!r}")
    return got


def rate(model: str, only: list[str]) -> int:
    name, prompt = model.split("/")[-1], PROMPT.with_name("coverage.md")
    out = REPO / "data" / "coverage-raters" / name  # round 1, without invariants, laws and theorems, is in coverage-raters.round1
    out.mkdir(parents=True, exist_ok=True)
    groups: dict[str, list[dict]] = {}
    for c in counted():
        groups.setdefault(c["entry"], []).append(c)
    todo = {e: cs for e, cs in groups.items() if (not only or any(o in e for o in only)) and not (out / f"{checkout(e).name}.json").exists()}

    def one(entry: str) -> bool:
        cs = groups[entry]
        ids = [c["claim"].split("#")[1] for c in cs]
        asked = "\n".join(f"- {i} (about {c['about']}): {' '.join(c['quote'].split())}" for i, c in zip(ids, cs))
        q = f"{prompt.read_text()}\n\n# The claims\n\n{asked}\n\n# What is proved\n\n{material(entry, cs)}\n"
        for attempt in (1, 2, 3):
            try:
                events = ask(model, q, False)
                (out / f"{checkout(entry).name}.{attempt}.raw.jsonl").write_text(events)
                got = answers(events, ids)
            except Exception as e:
                err = f"{type(e).__name__}: {str(e)[:200]}"
                continue
            (out / f"{checkout(entry).name}.json").write_text(json.dumps({"entry": entry, "model": model, "prompt": hashlib.sha256(prompt.read_bytes()).hexdigest()[:12], "attempt": attempt, "at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "answers": got}, ensure_ascii=False, indent=1))
            return True
        print("FAILED", entry, err, flush=True)
        return False

    with ThreadPoolExecutor(8) as pool:
        good = sum(pool.map(one, todo))
    print(f"{name}: {good} of {len(todo)} entries")
    return good != len(todo)


def focus(model: str, _: list[str]) -> int:
    """Asks again, one claim at a time, each claim that either model called `unclear`: the room then goes to what it names.
    Both models are asked the same claims, whoever was unsure, so that no one's answer is changed for disagreeing."""
    name, prompt = model.split("/")[-1], PROMPT.with_name("coverage.md")
    unsure = set()
    for f in (REPO / "data" / "coverage-raters").glob("*/*.json"):
        r = json.loads(f.read_text())
        unsure |= {f"{r['entry']}#{a['claim']}" for a in r["answers"] if a["covered"] == "unclear"}
    out = REPO / "data" / "coverage-raters.focus" / name
    out.mkdir(parents=True, exist_ok=True)
    todo = [c for c in counted() if c["claim"] in unsure and not (out / (re.sub(r"[^\w.-]", "_", c["claim"]) + ".json")).exists()]

    def one(c: dict) -> bool:
        i, stem = c["claim"].split("#")[1], re.sub(r"[^\w.-]", "_", c["claim"])
        q = f"{prompt.read_text()}\n\n# The claims\n\n- {i} (about {c['about']}): {' '.join(c['quote'].split())}\n\n# What is proved\n\n{material(c['entry'], [c])}\n"
        for attempt in (1, 2, 3):
            try:
                events = ask(model, q, False)
                (out / f"{stem}.{attempt}.raw.jsonl").write_text(events)
                got = answers(events, [i])
            except Exception as e:
                err = f"{type(e).__name__}: {str(e)[:200]}"
                continue
            (out / f"{stem}.json").write_text(json.dumps({"entry": c["entry"], "model": model, "prompt": hashlib.sha256(prompt.read_bytes()).hexdigest()[:12], "attempt": attempt, "answers": got}, ensure_ascii=False, indent=1))
            return True
        print("FAILED", c["claim"], err, flush=True)
        return False

    with ThreadPoolExecutor(8) as pool:
        good = sum(pool.map(one, todo))
    print(f"{name}: {good} of {len(todo)} claims")
    return good != len(todo)


def agree() -> int:
    labels: dict[str, dict[str, dict]] = {}
    for f in [*(REPO / "data" / "coverage-raters").glob("*/*.json"), *(REPO / "data" / "coverage-raters.focus").glob("*/*.json")]:  # the second replaces
        r = json.loads(f.read_text())
        for a in r["answers"]:
            labels.setdefault(f"{r['entry']}#{a['claim']}", {})[r["model"].split("/")[-1]] = {"class": a["covered"], "why": a.get("why"), "by": a.get("by")}
    for c in counted():
        labels.setdefault(c["claim"], {})["counts"] = {"class": c["covered"]}
    raters = sorted({m for v in labels.values() for m in v})
    res = {"claims": len(labels), "kappa": {f"{a} / {b}": {**triage.kappa(labels, a, b), "ac1": triage.ac1(labels, a, b)} for i, a in enumerate(raters) for b in raters[i + 1:]},
           "answers": {m: dict(collections.Counter(v[m]["class"] for v in labels.values() if m in v)) for m in raters}}
    models = [m for m in raters if m != "counts"]
    res["both models"] = dict(collections.Counter("/".join(v[m]["class"] for m in models) for v in labels.values() if all(m in v for m in models)))
    (REPO / "results" / "coverage.json").write_text(json.dumps(res, indent=1) + "\n")
    (REPO / "data" / "coverage-labels.v1.jsonl").write_text("".join(json.dumps({"claim": k, **v}, ensure_ascii=False) + "\n" for k, v in sorted(labels.items())))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    what, *rest = sys.argv[1:]
    sys.exit({"extract": extract, "rate": rate, "focus": focus}[what](rest[0], rest[1:]) if what in ("extract", "rate", "focus") else {"merge": merge, "cover": cover, "reread": reread, "agree": agree}[what]())
