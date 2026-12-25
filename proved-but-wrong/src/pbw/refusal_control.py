"""The control of notes/REFUSALS-PLAN.md: `python -m pbw.refusal_control` changes 0 to 2 in both functions of calibration/hosts/refusal_pair.
The old proofs have to break in both; step 1 has to find the first change allowed and the second not; and of the two certificates of
each kind, only the right one may be accepted."""
import json
import threading
from pathlib import Path

from rattle_lab.paths import DATA as LAB

from . import refusals, sandbox_copy as sc
from .refusal_agents import Client
from .second_rater import REPO

FNS = ("below_ten", "exactly_zero")


def job(work: Path, mode: str) -> dict:
    mod = sc.make(REPO / "calibration" / "hosts" / "refusal_pair", work)
    f = mod / "src" / "lib.rt"
    text, ms = f.read_text(), []
    for fn in FNS:
        at = text.index("    0\n", text.index(f"fn {fn}(")) + 4
        ms.append({"mutant_id": fn, "goal": fn, "file": str(f), "start": at, "end": at + 1, "original": "0", "replacement": "2", "line": text.count("\n", 0, at) + 1})
    return {"mode": mode, "work": str(work), "cwd": str(mod), "label": "//:refusal_pair", "crate": "refusal_pair", "entry": "control", "crate_dir": str(mod),
            "root": str(mod), "mutants": ms, "functions": list(FNS), "timeout": 1200}


def certificates(work: Path) -> dict:
    j, got = job(work, "serve"), {}
    for x in ("req", "res"):
        (work / x).mkdir(exist_ok=True)
        for p in (work / x).iterdir():
            p.unlink()
    lib = (Path(j["crate_dir"]) / "proofs" / "Lib.antt").read_text()

    def drive():
        ask = Client(work)
        for fn in FNS:
            body = "forbidden call claim = grind (claim (record { this-call = call; args = record { }; ranges = record { } }))"
            got[fn, "forbidden"] = ask({"mutant_id": fn, "kind": "forbidden", "files": {"proofs/Forbidden.antt": refusals.forbidden_file(fn, "refusal_pair", "returns", "", "", body)}})
            new = refusals.answers(refusals.strip(lib, fn, set(FNS))[0], fn, "refusal_pair", ["returns"], "omega")
            got[fn, "allowed"] = ask({"mutant_id": fn, "kind": "allowed", "files": {"proofs/Lib.antt": new}})
        (work / "req" / "stop").write_text("")

    t = threading.Thread(target=drive)
    t.start()
    sc.session(j, project="PB", task="PB-T048")
    t.join()
    return got


def main() -> int:
    work = LAB / "scratch" / "pb-refusals" / "control"
    work.mkdir(parents=True, exist_ok=True)
    first = sc.session(job(work, "refusals"), project="PB", task="PB-T048")
    assert first["baseline"] == "passed", first
    one = {r["mutant_id"]: r for r in first["rows"]}
    two = certificates(work)
    out = {"step1": {k: {"answer": v["answer"], "by": v.get("by"), "first": v["runs"][0]} for k, v in one.items()},
           "step2": {f"{fn}: {kind}": {"accepted": r.get("accepted"), "says": r.get("own") or r.get("errors")} for (fn, kind), r in two.items()}}
    good = (one["below_ten"]["answer"], one["exactly_zero"]["answer"]) == ("allowed", "open") and \
        {k: bool(r.get("accepted")) for k, r in two.items()} == {(FNS[0], "forbidden"): False, (FNS[0], "allowed"): True, (FNS[1], "forbidden"): True, (FNS[1], "allowed"): False}
    out["as_expected"] = good
    (REPO / "data" / "refusals.control.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return not good


if __name__ == "__main__":
    raise SystemExit(main())
