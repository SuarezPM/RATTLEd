"""TR-T028, the `community` source: every kept target of data/community.v1.json through C and I.

A `rattle_test` gives one row per unit test and a `rattle_binary` one row, run with no arguments and an empty stdin.
The code is untrusted: each compiler step, run and interpretation is in its own bwrap, with no network and the checkout
read-only. The harness of a test names its id in its source, so that C and I run the same program; it is otherwise
rattle's bazel/harness/plain.rt. No X: a .rt program has no twin. No R: stage0 takes one batch crate, not a crate graph.

Usage: python -m twinrattle.community_run WORK [ID-SUBSTRING]"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rattle_lab import corpus, sandbox

from . import campaign, community, execute
from .build_mir import LC, LIBS, RATTLE, RATTLE_DIR, library

DATA = community.DATA
LIBRARY = (RATTLE_DIR / "bazel-bin" / "library").resolve()
NAME = re.compile(r'\bname\s*=\s*"([^"]+)"')
HARNESS = """#![dialect(Rust)]
trait Outcome { fn status(self) -> u8; }
impl Outcome for () { fn status(self) -> u8 { 50 } }
impl Outcome for u8 { fn status(self) -> u8 { if self == 0 { 50 } else { 51 } } }
macro_rules! run { ($($id:literal => $test:path,)*) => { match std::hint::black_box(ID) { $($id => Outcome::status($test()),)* _ => 52 } }; }
macro_rules! with_tests { ($callback:ident) => { builtin # with_tests }; }
fn main() -> u8 { with_tests!(run) }
"""


IO_HARNESS = HARNESS.replace("with_tests", "with_io_tests").replace("fn main() -> u8 {", "fn main() -> u8 always io { ⊤ } {")
NO_SUCH_TEST = 52


def targets(root: Path) -> dict[str, dict]:
    out = {}
    for b in sorted(root.rglob("BUILD*")):
        if b.name not in ("BUILD", "BUILD.bazel") or not b.is_file():
            continue
        pkg = "" if b.parent == root else str(b.parent.relative_to(root))
        for rule, body in community._rules(b.read_text(errors="replace")):
            body = re.sub(r"#[^\n]*", "", body)
            if not (name := NAME.search(body)):
                continue
            attr = lambda a: (m[1] if (m := re.search(rf'\b{a}\s*=\s*"([^"]*)"', body)) else None)
            deps = [x for a in ("deps", "test_deps") if (m := re.search(rf"\b{a}\s*=\s*\[(.*?)\]", body, re.S)) for x in re.findall(r'"([^"]+)"', m[1])]
            crate = attr("crate")
            out[f"//{pkg}:{name[1]}"] = {"rule": rule, "name": name[1], "dir": b.parent, "root": attr("root"), "edition": attr("crate_edition"),
                                         "deps": [community._label(d, pkg) for d in deps if not d.startswith("@")],
                                         "outside": [d for d in deps if d.startswith("@") and "//library/" not in d],
                                         "crate": community._label(crate, pkg) if crate else None}
    return out


def order(ts: dict, label: str) -> list[str]:
    """`label` and the crates below it, dependencies first."""
    out: list[str] = []

    def visit(l: str) -> None:
        if l not in out:
            for d in ts[l]["deps"]:
                visit(d)
            out.append(l)
    visit(label)
    return out


def root_file(t: dict) -> Path:
    if t["root"]:
        return t["dir"] / t["root"].lstrip(":")
    stem = "main" if t["rule"] == "rattle_binary" else "lib"
    return next((p for s in (".rt", ".rs") if (p := t["dir"] / "src" / (stem + s)).exists()), t["dir"] / "src" / (stem + ".rt"))


class Refused(Exception):
    pass


class Build:
    def __init__(self, checkout: Path, work: Path):
        self.checkout, self.work = checkout, work
        work.mkdir(parents=True, exist_ok=True)

    def step(self, *args, timeout: float = 600) -> subprocess.CompletedProcess:
        argv = sandbox.build([str(RATTLE), *map(str, args)], self.work, mem_gib=8, ro=[self.checkout, LIBRARY])
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout)

    def must(self, *args) -> None:
        r = self.step(*args)
        if r.returncode != 0:
            raise Refused(f"{args[0]}: " + (r.stderr.strip().splitlines() or ["?"])[0][:200])

    @staticmethod
    def below(crates: list[str]) -> list[str]:
        out = []
        for c in LIBS + crates:
            d = LIBRARY / c / c if c in LIBS else Path("/work") / c
            out += ["--interface", f"{d}.rti", "--codegen-interface", f"{d}.rtc"]
        return out

    def exports(self, crates: list[str]) -> list[str]:
        return [str(LIBRARY / c / f"{c}.rtg") if c in LIBS else f"/work/{c}.rtg" for c in LIBS + crates]

    def crate(self, t: dict, below: list[str], tests: bool) -> None:
        """One library crate: its interface, code and MIR, as `rattle_library` makes them."""
        n, root = t["name"], root_file(t)
        opts = ["--crate-name", n, *LC, *self.below(below), *(["--tests"] if tests else [])]
        if t["edition"]:
            opts += ["--edition", f"{n}/{t['edition']}"]
        self.must("interface", *opts, "--output", f"/work/{n}.rti", "--codegen-output", f"/work/{n}.rtc", root)
        self.must("bodies", *opts, "--output", f"/work/{n}.rtb", "--export-output", f"/work/{n}.rtg", root)
        self.must("object", "--crate-name", n, *LC, "--output", f"/work/{n}.rts", f"/work/{n}.rtb", *self.exports(below))
        self.must("mir", *opts, "--output", f"/work/{n}.mir", root)

    def program(self, name: str, root: str, below: list[str]) -> tuple[dict, list[dict]]:
        """C and I of one program. The MIR of the library is in WORK's parent."""
        # The steps of Bazel's `rattle_binary`. `rattle build` would do it in one, but it sees no test of another crate.
        objects = [str(LIBRARY / x / f"{x}.rts") for x in LIBS] + [f"/work/{x}.rts" for x in below]
        try:
            self.must("bodies", "--crate-name", name, *LC, *self.below(below), "--output", f"/work/{name}.rtb", "--export-output", f"/work/{name}.rtg", root)
            self.must("object", "--crate-name", name, *LC, "--output", f"/work/{name}.rts", f"/work/{name}.rtb", *self.exports(below))
            self.must("link", "--crate-name", name, "--unproved", "--output", f"/work/{name}.exe", *objects, f"/work/{name}.rts")
        except Refused as e:
            return {"status": None, "built": False, "refusal": str(e)}, [{"seed": 0, "kind": "limit", "message": "not built by C"}]
        c = campaign._out(execute.run_binary(self.work / f"{name}.exe", b""))
        m = self.step("mir", "--crate-name", name, *LC, *self.below(below), "--output", f"/work/{name}.mir", root)
        if m.returncode != 0:
            return c, [{"seed": 0, "kind": "limit", "message": ("mir: " + m.stderr.strip())[:200]}]
        mirs = [str(self.work.parent / f"{x}.mir") for x in LIBS] + [f"/work/{x}.mir" for x in below]
        argv = sandbox.build([str(RATTLE), "interpret", "--crate-name", name, "--output", f"/work/{name}.out", *mirs, f"/work/{name}.mir"],
                             self.work, mem_gib=8, ro=[self.work.parent])
        try:
            p = subprocess.run(argv, capture_output=True, timeout=300)
        except subprocess.TimeoutExpired:
            return c, [{"seed": 0, "kind": "limit", "message": "timeout"}]
        out = self.work / f"{name}.out"
        return c, [campaign.interp_row(out.read_text().strip() if out.exists() else "", p.stdout)]

    def test(self, ident: str, names: list[str]) -> tuple[dict, list[dict]]:
        """One unit test. A test with `io` clauses is only in the second harness, as in Bazel's `rattle_test`."""
        for harness in (HARNESS, IO_HARNESS):
            (self.work / f"t{ident}.rt").write_text(harness.replace("ID)", f"0x{ident}u64)"))
            c, i = self.program(f"t{ident}", f"/work/t{ident}.rt", names)
            if c.get("status") != NO_SUCH_TEST:
                return c, i
        return {"status": None, "built": False, "refusal": "no harness has this test"}, [{"seed": 0, "kind": "limit", "message": "not built by C"}]


def run_target(ident: str, checkout: Path, label: str, work: Path) -> list[dict]:
    ts = targets(checkout)
    t = ts[label]
    b = Build(checkout, work / re.sub(r"\W+", "_", f"{ident}-{label}"))
    row = {"source": "community", "skipped_R": True}
    where = lambda case=None: {"path": f"{ident}{label}" + (f"#{case}" if case else "")}
    try:
        top = t["crate"] or label
        crates = order(ts, top)
        if outside := sorted({d for l in crates for d in ts[l]["outside"]}):
            raise Refused("needs " + ", ".join(outside))
        libs = crates if t["crate"] else crates[:-1]
        names: list[str] = []
        for l in libs:
            b.crate(ts[l], names, tests=t["crate"] == l)
            names.append(ts[l]["name"])
        if not t["crate"]:
            c, i = b.program(t["name"], str(root_file(t)), names)
            return [{**row, "origin": where(), "C": c, "I": i}]
        b.must("test-list", "--crate-name", names[-1], "--tests", *LC, *b.below(names[:-1]), "--output", "/work/tests.list", root_file(ts[top]))
        rows = []
        for line in (b.work / "tests.list").read_text().splitlines():
            ident_, name = line.split()[:2]
            c, i = b.test(ident_, names)
            rows.append({**row, "origin": where(name), "C": c, "I": i})
        return rows
    except (Refused, subprocess.TimeoutExpired, KeyError) as e:
        return [{**row, "origin": where(), "C": {"status": None, "built": False, "refusal": str(e)[:300]},
                 "I": [{"seed": 0, "kind": "limit", "message": "not built by C"}]}]


def main(argv: list[str]) -> int:
    work = Path(argv[0]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    library(work)
    entries = {j["id"]: j for j in map(json.loads, (community.CORPUS / "manifest.v1.jsonl").read_text().splitlines())}
    jobs = [(k, corpus.checkout(entries[k]), l, work) for k, v in json.loads((DATA / "community.v1.json").read_text()).items()
            for l in v["targets"] if len(argv) < 2 or argv[1] in k]
    out = DATA / "community.runs.jsonl" if len(argv) < 2 else work / "runs.jsonl"
    count: dict[str, int] = {}
    with ThreadPoolExecutor(3) as pool, out.open("w") as fh:
        for rows in pool.map(lambda j: run_target(*j), jobs):
            for r in rows:
                r["batch_id"] = f"TR-BATCH-{campaign.ulid.new()}"
                res = campaign._finish(r, None)
                fh.write(json.dumps(res, ensure_ascii=False) + "\n")
                fh.flush()
                count[res["class"]] = count.get(res["class"], 0) + 1
            print(rows[0]["origin"]["path"], len(rows), rows[0]["C"].get("refusal", ""), count, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
