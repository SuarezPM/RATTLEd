"""PB-T040: what the theorem about each proved program says of the program as a whole. `python -m pbw.mainclaims` writes results/main-claims.json.

The verdict of a binary claims what `main` promises, and that no undefined behaviour happens. If `main` has no clause, then nothing that
the program prints or returns is part of the theorem, however much its functions promise. `#[unconfined]` gives up the claim about IO.
A program counts if its rule doesn't say `proved = False`, in a project that builds as proved. Benchmarks and examples count apart."""
import json
import re
from collections import Counter
from pathlib import PurePosixPath

from .calib import REPO
from .figures import MANIFEST, rows
from .tb import checkout

SIDE = re.compile(r"(^|/)(bench\w*|examples?|demos?|tests?|tools?|projects)(/|$)")


def says(main: dict) -> str:
    """`contract` if a clause speaks of the result, the output or the inputs; `mark` for #[total] and #[never_panics] alone; else `nothing`."""
    if any(c["kind"] != "requires" for c in main["clauses"]):
        return "contract"
    return "mark" if {"total", "never_panics"} & set(main["marks"]) else "nothing"


def dialect(entry: str, at: str) -> list[dict]:
    """`main` of a program in the Rust dialect (main.rs). The index has only .rt files. Clauses would need `ensures` or `always` in its text."""
    f = checkout(entry) / at / "src" / "main.rs"
    if not f.exists() or "fn main" not in (t := f.read_text()):
        return []
    return [{"marks": ["unconfined"] if "unconfined" in t else [], "clauses": [{"kind": "ensures", "text": "in the Rust dialect: read by hand"}] if re.search(r"\b(ensures|always)\b", t) else []}]


def programs(index: dict) -> list[dict]:
    out = []
    mains = [f for f in index["functions"] if f.get("name") == "main" and "::" not in f["item_path"]]
    for package, rules in index["rules"].items():
        at = package.removeprefix("//")
        for r in rules:
            if r["kind"] != "rattle_binary" or str(r.get("proved")) == "False":
                continue
            root = str(PurePosixPath(at) / (r["root"].strip("\"'") if isinstance(r.get("root"), str) else "src/main.rt"))
            here = [f for f in mains if f["file"] == root] or dialect(index["id"], at)
            out.append({"entry": index["id"], "target": f"{package}:{r['name']}", "side": bool(SIDE.search(at)), "says": says(here[0]) if here else "main not found",
                        "unconfined": bool(here) and "unconfined" in here[0]["marks"], "clauses": [f"{c['kind']} {{{c['text']}}}" for c in here[0]["clauses"]] if here else []})
    return out


def main() -> None:
    proved = {m["id"] for m in rows(MANIFEST) if m["build_status"] == "proved"}
    ps = [p for x in rows(REPO / "data" / "index.v1.jsonl") if x["id"] in proved for p in programs(x)]
    s = {"programs": len(ps), "entries": len({p["entry"] for p in ps}), "says": Counter(p["says"] for p in ps), "own says": Counter(p["says"] for p in ps if not p["side"]),
         "own": sum(not p["side"] for p in ps), "own entries": len({p["entry"] for p in ps if not p["side"]}), "unconfined": sum(p["unconfined"] for p in ps), "rows": ps}
    (REPO / "results" / "main-claims.json").write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n")
    print({k: v for k, v in s.items() if k != "rows"})
    for p in ps:
        print(p["entry"][3:].split("@")[0], p["target"], p["says"], "unconfined" if p["unconfined"] else "", "side" if p["side"] else "", " ".join(p["clauses"])[:160])


if __name__ == "__main__":
    main()
