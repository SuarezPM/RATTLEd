"""TR-T026: the `community` source — runnable programs and tests of corpus manifest v1 whose runs can be compared:
single-threaded, no FFI, no network, clock or randomness, in their own sources and in those of their local deps.

Static and textual: it reads the checkouts, runs nothing of them. `python -m twinrattle.community` writes
data/community.v1.json and the JSONL that `lab corpus set-in-tr --file` takes."""
from __future__ import annotations

import json
import re
from pathlib import Path

WORKSPACES = Path(__file__).resolve().parents[3]
CORPUS = WORKSPACES / "lab" / "corpus"
DATA = Path(__file__).resolve().parents[2] / "data"
RUNNABLE = {"rattle_binary", "rattle_test", "program_test"}
RULE = re.compile(r"(?m)^(\w+)\(\s*$|^(\w+)\((?=\s*name)")
WHY = {
    "ffi": re.compile(r'extern\s+"(?:C|system)"|#\[link\b|\basm!|\basm\s+fn'),
    "threads": re.compile(r"\bthread::|\bspawn\s*\("),
    "network": re.compile(r"\bnet::|\bTcp(?:Listener|Stream)\b|\bUdpSocket\b"),
    "clock-or-random": re.compile(r"\bInstant\b|\bSystemTime\b|\bgetrandom\b"),
}


def _rules(build: str) -> list[tuple[str, str]]:
    """(rule, body) for each top-level call of a BUILD file."""
    out = []
    for m in RULE.finditer(build):
        depth, i = 1, build.index("(", m.start()) + 1
        start = i
        while i < len(build) and depth:
            depth += {"(": 1, ")": -1}.get(build[i], 0)
            i += 1
        out.append((m.group(1) or m.group(2), build[start:i - 1]))
    return out


def _label(text: str, package: str) -> str | None:
    if text.startswith("@"):
        return None
    pkg, _, name = text.partition(":")
    pkg = pkg[2:] if pkg.startswith("//") else package
    return f"//{pkg}:{name or pkg.rsplit('/', 1)[-1]}"


def scan_repo(root: Path) -> dict:
    targets = {}
    for b in sorted(root.rglob("BUILD*")):
        if b.name not in ("BUILD", "BUILD.bazel") or not b.is_file():
            continue
        pkg = "" if b.parent == root else str(b.parent.relative_to(root))
        for rule, body in _rules(b.read_text(errors="replace")):
            name = re.search(r'\bname\s*=\s*"([^"]+)"', body)
            if name:
                deps = re.search(r"\b(?:deps)\s*=\s*\[(.*?)\]", body, re.S)
                targets[f"//{pkg}:{name[1]}"] = (rule, b.parent, body, [
                    l for t in re.findall(r'"([^"]+)"', deps[1] if deps else "") if (l := _label(t, pkg))])
    kept, excluded = [], {}
    for label, (rule, *_rest) in targets.items():
        if rule not in RUNNABLE:
            continue
        seen, todo, why = set(), [label], set()
        while todo:
            t = todo.pop()
            if t in seen or t not in targets:
                continue
            seen.add(t)
            _, folder, body, deps = targets[t]
            todo += deps
            if re.search(r"\b(?:image|images|linkopts)\s*=", body):
                why.add("ffi")
            for f in _sources(folder, body):
                code = re.sub(r"//[^\n]*", "", f.read_text(errors="replace"))
                why |= {k for k, rx in WHY.items() if rx.search(code)}
        if why:
            excluded[label] = sorted(why)
        else:
            kept.append(label)
    return {"targets": kept, "excluded": excluded}


def _sources(folder: Path, body: str) -> list[Path]:
    """The target's `srcs` if they are listed one by one, else its package's src/ (Rattle's default)."""
    srcs = re.search(r"\bsrcs\s*=\s*\[(.*?)\]", body, re.S)
    if srcs and "glob" not in body[max(0, srcs.start() - 1):srcs.end()]:
        return [p for s in re.findall(r'"([^"]+)"', srcs[1]) if (p := folder / s.lstrip(":")).is_file()]
    return sorted(p for p in (folder / "src").rglob("*") if p.suffix in (".rt", ".rs") and p.is_file())


def scan() -> tuple[dict, list[dict]]:
    report, rows = {}, []
    for line in (CORPUS / "manifest.v1.jsonl").read_text().splitlines():
        e = json.loads(line)
        if e["build_status"] not in ("proved", "built-unproved"):
            rows.append({"id": e["id"], "in_tr": False})
            continue
        r = report[e["id"]] = scan_repo(CORPUS / "checkouts" / e["id"][3:].replace("@", "_"))
        rows.append({"id": e["id"], "in_tr": bool(r["targets"])})
    return report, rows


if __name__ == "__main__":
    report, rows = scan()
    (DATA / "community.v1.json").write_text(json.dumps(report, indent=1) + "\n")
    (DATA / "community.in_tr.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"in_tr: {sum(r['in_tr'] for r in rows)} of {len(rows)} entries, {sum(len(r['targets']) for r in report.values())} targets")
