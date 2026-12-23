"""Lint detectors D01–D28 (PB-FR-002). Static: they read source text only and emit STATIC-tier observations.

Each detector reports *candidates*: a human (triage) or a later technique decides whether a candidate is a
real specification-fidelity defect. Precision is measured on the calibration set (PB-SC-002).
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from rattle_lab import corpus as labcorpus
from rattle_lab import ulid

from .. import anttlex, buildfile, rtscan

CATALOGUE = {d["id"]: d for d in json.loads((Path(__file__).parent / "catalogue.json").read_text())}
VENDORED = re.compile(r"(^|/)(rattle|antt|third_party|vendor|x86-model|reference)/")
CELLS = ("Cell", "RefCell", "OnceCell", "Mutex", "RwLock", "OnceLock", "LazyCell", "LazyLock", "TakeOnce", "Atomic", "Weak",
         "MaybeUninit", "Waker", 'extern "C" fn')
README_CLAIM = re.compile(r"\b(formally\s+)?(verified|proved|proven|provably|machine-checked|safe)\b", re.I)
# D28 precision: auxiliary targets (tests, examples, benches, fixtures, demos, dev/fast/unproved variants) are not the
# thing a README's claim is about; a README that itself discloses unproved parts makes no overclaim.
D28_AUX = re.compile(r"(^|[/:_-])(tests?|examples?|bench(es|marks?)?|fixtures?|demos?|experiments?|scaffold|golden|"
                     r"unproved|dev|fast|harness|samples?)([/:_.-]|$)", re.I)
D28_DISCLOSED = re.compile(r"proved\s*=\s*false|\bunproved\b|\bnot\s+(yet\s+)?(proved|proven|verified)\b|\baxioms?\b", re.I)
SUFFIXED = re.compile(r"^-?\d+(u8|u16|u32|u64|u128|usize|i8|i16|i32|i64|i128|isize)$|^-\d+$|^'.'$|^b?'\\?.'$")
CMP = re.compile(r"(?<![\w.])([A-Za-z_][\w.]*)\s*(<|≤|>|≥|≡)\s*(\d+)(?![\w.])|(?<![\w.])(\d+)\s*(<|≤|>|≥|≡)\s*([A-Za-z_][\w.]*)(?![\w.])")


@dataclass
class Crate:
    root: Path
    files: dict[str, str]           # rel path -> text (.rt)
    items: list[rtscan.FnItem]
    consts: dict[str, str]          # NAME -> where ("root" | "module" | "impl" | "body")
    variants: set[str]
    crate_marks: set[str]
    trait_renames: dict[str, str]   # alias -> original
    specs: dict[str, str]           # rel path -> text (.antt under specs/ or proofs/)


def _consts(text: str) -> dict[str, str]:
    out = {}
    toks = rtscan.tokenize(text)
    depth_kind: list[str] = []
    pending = "root"
    for i, t in enumerate(toks):
        if t.kind == "ident" and t.text in ("mod", "impl", "trait", "fn"):
            pending = {"mod": "module", "impl": "impl", "trait": "impl", "fn": "body"}[t.text]
        elif t.text == "{" and t.kind == "punct":
            depth_kind.append(pending)
            pending = depth_kind[-1] if depth_kind else "root"
        elif t.text == "}" and t.kind == "punct":
            if depth_kind:
                depth_kind.pop()
            pending = depth_kind[-1] if depth_kind else "root"
        elif t.kind == "ident" and t.text in ("const", "static") and i + 1 < len(toks) and toks[i + 1].kind == "ident":
            name = toks[i + 1].text if toks[i + 1].text != "mut" else (toks[i + 2].text if i + 2 < len(toks) else "")
            if name and name != "fn":
                out.setdefault(name, depth_kind[-1] if depth_kind else "root")
        elif t.text == ";" and t.kind == "punct" and not depth_kind:
            pending = "root"
    return out


def _variants(text: str) -> set[str]:
    out = set()
    for m in re.finditer(r"\benum\s+\w+\s*(<[^{]*>)?\s*\{", text):
        depth, j = 1, m.end()
        body = []
        while j < len(text) and depth:
            c = text[j]
            depth += c == "{"
            depth -= c == "}"
            body.append(c)
            j += 1
        b = re.sub(r"\([^)]*\)|\{[^}]*\}|#\[[^\]]*\]|//[^\n]*", "", "".join(body[:-1]))
        out |= {v.strip().split("=")[0].strip() for v in b.split(",") if v.strip() and v.strip()[0].isupper()}
    return out


def load_crate(root: Path) -> Crate:
    files, items, consts, variants, marks, renames, specs = {}, [], {}, set(), set(), {}, {}
    for f in sorted(root.rglob("*.rt")):
        rel = str(f.relative_to(root))
        if VENDORED.search(rel) or not f.is_file():
            continue
        text = f.read_text(errors="replace")
        files[rel] = text
        try:
            items += rtscan.scan_text(text, rel)
        except Exception:
            continue
        for k, v in _consts(text).items():
            consts.setdefault(k, v)
        variants |= _variants(text)
        marks |= set(re.findall(r"#!\[(total|never_panics)\]", text))
        for m in re.finditer(r"\buse\s+[\w:]*::(\w+)\s+as\s+(\w+)", text):
            renames[m.group(2)] = m.group(1)
    for f in sorted(root.rglob("*.antt")):
        rel = str(f.relative_to(root))
        if VENDORED.search(rel) or not f.is_file():
            continue
        if "/specs/" in "/" + rel or "/proofs/" in "/" + rel:
            specs[rel] = f.read_text(errors="replace")
    return Crate(root, files, items, consts, variants, marks, renames, specs)


def _params(it: rtscan.FnItem) -> dict[str, str]:
    out = {}
    depth, cur = 0, []
    for ch in it.params + ",":
        if ch in "<([{":
            depth += 1
        elif ch in ">)]}":
            depth -= 1
        if ch == "," and depth == 0:
            p = "".join(cur).strip()
            cur = []
            if ":" in p:
                name, ty = p.split(":", 1)
                name = name.replace("mut ", "").replace("&", "").strip()
                if name.isidentifier():
                    out[name] = ty.strip()
            continue
        cur.append(ch)
    return out


def _arms(text: str) -> list[str]:
    """Pattern texts of `elim`/`[ … ↦ … | … ↦ … ]` arms in a clause."""
    pats = []
    for m in re.finditer(r"(?:\[|\|)\s*([^\[\]|↦]+?)\s*↦", text):
        pats.append(m.group(1))
    return pats


def _obs(entry: str, det: str, file: str, line_start: int, line_end: int, item_path: str, snippet: str,
         clause_name: str | None = None, extra: dict | None = None) -> dict:
    tgt = {"file": file, "line_start": max(1, line_start), "line_end": max(1, line_end, line_start), "item_path": item_path}
    if clause_name:
        tgt["clause_name"] = clause_name
    res = {"detector": det, "snippet": snippet[:300], "suggested_fix": CATALOGUE[det]["fix"]}
    if extra:
        res.update(extra)
    return {"obs_id": f"PB-O-{ulid.new()}", "technique": "lint", "entry": entry, "target": tgt, "tier": "STATIC",
            "result": res, "run_ids": [os.environ["LAB_RUN_ID"]] if os.environ.get("LAB_RUN_ID") else []}


def _interval_unsat(texts: list[str]) -> str | None:
    """D25: conjunction of `x op c` facts over naturals with an empty interval for some x."""
    lo: dict[str, int] = {}
    hi: dict[str, int] = {}
    for t in texts:
        if any(w in t for w in ("→", "⊎", "∨", "elim", "λ", "cond")):
            continue  # only plain conjunctions of comparisons
        for m in CMP.finditer(t):
            if m.group(1):
                v, op, c = m.group(1), m.group(2), int(m.group(3))
            else:
                c, op, v = int(m.group(4)), {"<": ">", "≤": "≥", ">": "<", "≥": "≤", "≡": "≡"}[m.group(5)], m.group(6)
            if op == "<":
                hi[v] = min(hi.get(v, 1 << 62), c - 1)
            elif op == "≤":
                hi[v] = min(hi.get(v, 1 << 62), c)
            elif op == ">":
                lo[v] = max(lo.get(v, 0), c + 1)
            elif op == "≥":
                lo[v] = max(lo.get(v, 0), c)
            elif op == "≡":
                lo[v] = max(lo.get(v, 0), c)
                hi[v] = min(hi.get(v, 1 << 62), c)
    for v in set(lo) | set(hi):
        if lo.get(v, 0) > hi.get(v, 1 << 62):
            return f"{v} ∈ [{lo.get(v, 0)}, {hi.get(v)}]"
    return None


def lint_crate(c: Crate, entry: str, readme: str = "", build_rules: dict | None = None) -> list[dict]:
    out: list[dict] = []
    prelude_like = {"min", "max", "length", "take", "drop", "map", "reverse"}
    for it in c.items:
        params = _params(it)
        clauses = it.clauses
        for cl in clauses:
            text = cl.text
            toks = anttlex.tokens(text)
            # D01/D02/D03: pattern binders
            for pat in _arms(text):
                ptoks = [t for t in anttlex.tokens(pat) if t not in anttlex.BRACKETS]
                for pt in ptoks[1:] if len(ptoks) > 1 else ptoks:
                    if pt in c.consts or pt in params:
                        out.append(_obs(entry, "D01", it.file, cl.line_start, cl.line_end, it.item_path, f"pattern `{pat}` binds `{pt}`", cl.name))
                    elif pt in c.variants or ("::" in pt and pt.split("::")[-1] in c.variants):
                        out.append(_obs(entry, "D02", it.file, cl.line_start, cl.line_end, it.item_path, f"pattern `{pat}` uses variant `{pt}`", cl.name))
                    elif SUFFIXED.match(pt):
                        out.append(_obs(entry, "D03", it.file, cl.line_start, cl.line_end, it.item_path, f"pattern `{pat}` has literal `{pt}`", cl.name))
            # D04: let patterns with constructors/literals; glued operators
            for m in re.finditer(r"\blet\s+(\(?[^=]+?\)?)\s*=", text):
                p = m.group(1)
                if "::" in p or re.search(r"\b\d+[ui]\d+\b|\b[A-Z][a-z]\w*\b", p):
                    out.append(_obs(entry, "D04", it.file, cl.line_start, cl.line_end, it.item_path, f"let pattern `{p.strip()}`", cl.name))
            for t in toks:
                op = anttlex.glued_operator(t)
                if op and not t.startswith(("◌", "\"")) and not re.match(r"^[\w.]+-[\w-]+$", t):
                    out.append(_obs(entry, "D04", it.file, cl.line_start, cl.line_end, it.item_path, f"glued operator `{t}` is one name", cl.name))
                    break
            # D05: T-Trait with a renamed trait import
            for alias, orig in c.trait_renames.items():
                if re.search(rf"\b[\w]+-({re.escape(alias)}|{re.escape(orig)})\b", text) and alias != orig:
                    out.append(_obs(entry, "D05", it.file, cl.line_start, cl.line_end, it.item_path, f"`-{alias}` under `use … {orig} as {alias}`", cl.name))
            # D06: AnTT arithmetic semantics
            if " - " in text and cl.kind in ("ensures", "requires"):
                out.append(_obs(entry, "D06", it.file, cl.line_start, cl.line_end, it.item_path, "saturating ℕ subtraction `a - b` in a clause", cl.name, {"subkind": "saturating-sub"}))
            if "--" in text:
                out.append(_obs(entry, "D06", it.file, cl.line_start, cl.line_end, it.item_path, "`--` starts an AnTT comment inside a clause", cl.name, {"subkind": "comment"}))
            if re.search(r"\s/\s+(?![1-9]\d*\b)", text):  # a division whose divisor is not a positive literal
                out.append(_obs(entry, "D06", it.file, cl.line_start, cl.line_end, it.item_path, "division in a clause: `/ 0` is 0 in AnTT", cl.name, {"subkind": "div"}))
            # D10: rebinding a parameter
            for m in re.finditer(r"λ\s+([\w\s]+)\.|\(\s*(\w+)\s*:|\blet\s+(\w+)\b", text):
                for name in " ".join(g for g in m.groups() if g).split():
                    if name in params:
                        out.append(_obs(entry, "D10", it.file, cl.line_start, cl.line_end, it.item_path, f"`{name}` rebinds a parameter", cl.name))
            # D11: .new in a precondition (or closure / spec clauses)
            if ".new" in text and (cl.kind == "requires" or (cl.kind == "spec") or it.name.startswith("closure@")):
                out.append(_obs(entry, "D11", it.file, cl.line_start, cl.line_end, it.item_path, f"`.new` in `{cl.kind}`", cl.name))
            # D12: existential over a struct
            if re.search(r"\(\s*\w+\s*:\s*types\.\w+\s*\)\s*×", text):
                out.append(_obs(entry, "D12", it.file, cl.line_start, cl.line_end, it.item_path, "existential over types.T ignores its invariant", cl.name))
            # D16: equality over opaque cells
            if "≡" in text:
                for pn, ty in params.items():
                    if any(re.search(rf"\b{re.escape(k)}\b", ty) for k in CELLS) and re.search(rf"\b{re.escape(pn)}\b", text):
                        out.append(_obs(entry, "D16", it.file, cl.line_start, cl.line_end, it.item_path, f"equality over `{pn}: {ty}`", cl.name))
            # D17: bytes_in/bytes_out
            if re.search(r"\bbytes_(in|out)\b", text):
                out.append(_obs(entry, "D17", it.file, cl.line_start, cl.line_end, it.item_path, "bytes_in/bytes_out miss pwrite64 and reopened descriptors", cl.name, {"subkind": "bytes"}))
            # D21: quantifier over types.S
            if re.search(r"\(\s*\w+\s*:\s*types\.\w+\s*\)\s*→", text):
                out.append(_obs(entry, "D21", it.file, cl.line_start, cl.line_end, it.item_path, "∀ over types.S ranges over more values than the program has", cl.name))
            # D22: .0 on a one-tuple parameter
            for pn, ty in params.items():
                if re.fullmatch(r"\(\s*[^,()]+,\s*\)", ty) and f"{pn}.0" in text:
                    out.append(_obs(entry, "D22", it.file, cl.line_start, cl.line_end, it.item_path, f"`{pn}.0` on one-tuple `{ty}`", cl.name))
            # D23: mixed-script identifiers
            for t in toks:
                scripts = {unicodedata.name(ch, "?").split()[0] for ch in t if ch.isalpha()}
                if "LATIN" in scripts and scripts & {"CYRILLIC", "GREEK"} and not t.startswith(("λ", "ℕ", "ℤ")):
                    out.append(_obs(entry, "D23", it.file, cl.line_start, cl.line_end, it.item_path, f"mixed-script name `{t}`", cl.name))
            # D26: tautological ensures
            if cl.kind == "ensures":
                t = text.strip()
                m = re.fullmatch(r"(.+?)\s*(≡|≤)\s*(.+)", t)
                if t in ("⊤", "tt", "Unit") or (m and m.group(1).strip() == m.group(3).strip()):
                    out.append(_obs(entry, "D26", it.file, cl.line_start, cl.line_end, it.item_path, f"tautology `{t[:80]}`", cl.name))
        # function-level detectors
        reqs = [cl.text for cl in clauses if cl.kind == "requires" and not cl.star and cl.name is None]
        if len(reqs) >= 1:
            why = _interval_unsat(reqs)
            if why:
                out.append(_obs(entry, "D25", it.file, it.line_start, it.line_end, it.item_path, f"requires unsatisfiable: {why}", None, {"constraints": reqs[:6]}))
        lock_reqs = [cl for cl in clauses if cl.kind == "requires" and re.search(r"\b(level|levels|locks?|held)\b", cl.text)]
        if len(lock_reqs) >= 2:
            out.append(_obs(entry, "D19", it.file, it.line_start, it.line_end, it.item_path, "several lock-level preconditions", None))
        ens = [cl for cl in clauses if cl.kind == "ensures"]
        if ens and it.ret not in ("", "()", "!") and not any(re.search(r"\bresult\b|\.new\b", cl.text) for cl in ens) and not it.name.startswith("closure@"):
            out.append(_obs(entry, "D27", it.file, it.line_start, it.line_end, it.item_path, f"returns `{it.ret}` but no ensures mentions result or .new", None))
        if not it.is_main and any(cl.kind in ("requires", "ensures") and cl.name == "io" for cl in clauses) and not any(cl.kind == "always" for cl in clauses):
            out.append(_obs(entry, "D17", it.file, it.line_start, it.line_end, it.item_path, "requires/ensures io without always io allows any IO", None, {"subkind": "no-always"}))
        if it.generics and ":" in it.generics and set(it.marks) & {"total", "never_panics"}:
            out.append(_obs(entry, "D18", it.file, it.line_start, it.line_end, it.item_path, f"generic {it.marks} with bounds {it.generics[:60]}", None))
        last_impl = re.findall(r"\bimpl\b[^{\n]*", "\n".join(c.files.get(it.file, "").splitlines()[:it.line_start])) if it.name == "fmt" else []
        if last_impl and "Display" in last_impl[-1] and not any(re.search(r"\b(Ok|Err)\b", cl.text) for cl in ens):
            out.append(_obs(entry, "D20", it.file, it.line_start, it.line_end, it.item_path, "Display::fmt contract allows returning an error", None))
        if "::" in it.item_path and not it.name.startswith("closure@"):
            parent = next((p for p in c.items if p.item_path == it.item_path.rsplit("::", 1)[0] and p.body), None)
            if parent:
                pparams = set(_params(parent)) | set(re.findall(r"\b([A-Z]\w*)\b", parent.generics))
                hit = [n for n in pparams if any(re.search(rf"\b{re.escape(n)}\b", cl.text) for cl in clauses)]
                if hit:
                    out.append(_obs(entry, "D08", it.file, it.line_start, it.line_end, it.item_path, f"nested item's clauses mention outer {hit}", None))
        # D14: spec ending in `requires run ensures` under a crate mark, without #[partial]
        for cl in clauses:
            if cl.kind == "spec" and re.search(r"requires\s+run\s+ensures\s*$", cl.text.strip().rstrip("}").strip()) and c.crate_marks and "partial" not in it.marks:
                out.append(_obs(entry, "D14", it.file, cl.line_start, cl.line_end, it.item_path, f"spec replaces #![{', '.join(sorted(c.crate_marks))}]", None))
        # D09: types.NAME that is not a root constant
        for cl in clauses:
            for m in re.finditer(r"\btypes\.([A-Za-z_][\w]*)\b", cl.text):
                n = m.group(1)
                if c.consts.get(n) in ("module", "impl", "body"):
                    out.append(_obs(entry, "D09", it.file, cl.line_start, cl.line_end, it.item_path, f"`types.{n}` is a {c.consts[n]} constant", cl.name))
        # D13: positional field use in closure clauses
        if it.name.startswith("closure@"):
            for cl in clauses:
                if re.search(r"\b\w+\.[0-9]\b", cl.text):
                    out.append(_obs(entry, "D13", it.file, cl.line_start, cl.line_end, it.item_path, "closure clause uses positional fields", cl.name))
    # spec-file detectors
    for rel, text in c.specs.items():
        for n, line in enumerate(text.splitlines(), 1):
            m_std = re.match(r"\s*from\s+(std|native)\.(\w+)\s+use", line)
            shadow = m_std and any(Path(k).stem in (m_std.group(1), m_std.group(2)) or f"/{m_std.group(1)}/" in "/" + k for k in c.specs)
            if re.search(r"from\s+Rattle\.[\w.]+\.specs\s+use\s+.*◌", line) or shadow:
                out.append(_obs(entry, "D07", rel, n, n, rel, line.strip()))
            if re.search(r"\(\s*\w+\s*:\s*types\.\w+\s*\)\s*×", line):
                out.append(_obs(entry, "D12", rel, n, n, rel, line.strip()))
            if rel.endswith("Allows.antt") and re.search(r"\bmain\b|impl-\w+-\d+\b|\basync\b", line):
                out.append(_obs(entry, "D15", rel, n, n, rel, line.strip()))
    # source-text detectors: ghost imports of operators, tab/NBSP before --
    for rel, text in c.files.items():
        for n, line in enumerate(text.splitlines(), 1):
            if re.search(r"ghost\s*\{\s*from\s+Rattle\.[\w.]+\.specs\s+use\s+[^}]*◌", line):
                out.append(_obs(entry, "D07", rel, n, n, rel, line.strip()))
            if re.search(r"[\t ]--", line) and "//" not in line.split("--")[0]:
                out.append(_obs(entry, "D24", rel, n, n, rel, repr(line.strip())[:120]))
    # D28: README claims vs released targets
    if readme and build_rules is not None and not D28_DISCLOSED.search(readme):
        claims = sorted({m.group(0).lower() for m in README_CLAIM.finditer(readme)})
        weak = []
        for pkg, rules in build_rules.items():
            for r in rules:
                if D28_AUX.search(f"{pkg}:{r.name}"):
                    continue
                if r.attrs.get("proved") == "False" or r.attrs.get("axioms") not in (None, [], "[]") or r.attrs.get("unproved") not in (None, [], "[]"):
                    weak.append(f"{pkg}:{r.name}")
        if claims and weak:
            out.append(_obs(entry, "D28", "README.md", 1, 1, "README.md", f"README says {claims[:4]}; targets {weak[:4]} are proved = False / have unproved modules or axioms",
                            None, {"readme_words": claims, "weak_targets": weak}))
    return out


def run_corpus(version: str, out: Path, only: str | None = None) -> int:
    rows = labcorpus.load(version)
    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    if only is None and out.exists():  # a full run replaces the earlier lint rows; other techniques' rows stay
        keep = [l for l in out.read_text().splitlines(True) if json.loads(l).get("technique") != "lint"]
        out.write_text("".join(keep))
    with open(out, "a") as fh:
        for ce in rows:
            if ce["build_status"] == "upstream-gone" or (ce.get("index_audit") or {}).get("kind") == "fork" or (only and only not in ce["id"]):
                continue
            root = labcorpus.checkout(ce)
            crate = load_crate(root)
            if not crate.files:
                continue
            readme = next((p.read_text(errors="replace") for p in (root / "README.md", root / "readme.md", root / "README") if p.exists()), "")
            obs = lint_crate(crate, ce["id"], readme, buildfile.parse_tree(root))
            for o in obs:
                fh.write(json.dumps(o, ensure_ascii=False) + "\n")
            n += len(obs)
            print(f"[lint] {ce['id']}: {len(obs)} candidates ({len(crate.files)} .rt)", flush=True)
    return n
