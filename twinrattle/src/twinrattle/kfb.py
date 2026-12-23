"""Known-fault benchmark (KFB, TR-FR-006): one item per documented front-end fault, with its verbatim source."""
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RATTLE = REPO.parents[1] / "rattle" / "rattle"
TM = RATTLE / "docs" / "THREAT_MODEL_DETAILS.md"
REF = RATTLE / "reference" / "README.md"


def _bullets(path: Path, start: int, stop: int, section_re: str = r"^#{2,3} ") -> list[tuple[int, str, str]]:
    """(line, section, text) for each top-level `- ` bullet between start and stop (1-based, inclusive)."""
    lines = path.read_text().splitlines()
    out, section = [], ""
    for n in range(start, min(stop, len(lines)) + 1):
        line = lines[n - 1]
        if re.match(section_re, line):
            section = line.lstrip("#").strip()
        elif line.startswith("**") and line.endswith("**"):
            section = line.strip("*")
        elif line.startswith("- "):
            out.append((n, section, line[2:].strip()))
    return out


def items() -> list[dict]:
    out = []
    for n, (line, section, text) in enumerate(_bullets(TM, 285, 376), 1):
        out.append({"kfb_id": f"KFB-{n:03d}", "source": "THREAT_MODEL_DETAILS.md", "line": line, "section": section, "quote": text})
    ref = _bullets(REF, 64, 93)
    for n, (line, section, text) in enumerate(ref, 1):
        out.append({"kfb_id": f"KFB-R{n:02d}", "source": "reference/README.md", "line": line, "section": "Known faults", "quote": text})
    nv = _bullets(REF, 95, 137)
    for n, (line, section, text) in enumerate(nv, 1):
        out.append({"kfb_id": f"KFB-N{n:02d}", "source": "reference/README.md", "line": line, "section": f"No verdict: {section}", "quote": text})
    return out


def scaffold(root: Path | None = None) -> int:
    root = root or REPO / "kfb" / "items"
    n = 0
    for it in items():
        d = root / it["kfb_id"]
        d.mkdir(parents=True, exist_ok=True)
        meta = d / "meta.json"
        old = json.loads(meta.read_text()) if meta.exists() else {}
        it = {**it, "status": old.get("status", "todo"), "detected_by": old.get("detected_by", []), "expected_detection": old.get("expected_detection"),
              **{k: old[k] for k in ("expected_refusal", "not_expressible", "edition", "twin", "outcomes") if k in old}}
        meta.write_text(json.dumps(it, indent=1, ensure_ascii=False) + "\n")
        n += 1
    return n


def make_twin(src: str) -> str:
    """The same program for rustc: Rattle's `fn main() -> u8` becomes a function whose result is the exit status."""
    if "fn main() -> u8" not in src:
        raise ValueError("auto twin needs `fn main() -> u8`")
    import re as _re

    src = _re.sub(r"(?m)^\s*#\[derive\(Drop\)\]\n", "", src)  # Rust has no derivable `Drop`
    src = _re.sub(r"#\[derive\(([^)]*)\)\]", lambda m: "#[derive(" + ", ".join(t for t in (x.strip() for x in m.group(1).split(",")) if t != "Drop") + ")]", src)
    return src.replace("fn main() -> u8", "fn rattle_main() -> u8", 1) + "\nfn main() {\n    std::process::exit(rattle_main() as i32);\n}\n"


def key(o: dict) -> tuple:
    """What a run did. A panic is SIGILL in Rattle and exit status 101 in rustc."""
    panics = o.get("signal") == 4 or o.get("status") == 101
    return (o.get("refused") is not None, "panic" if panics else o.get("status"), None if panics else o.get("signal"), o.get("stdout_sha256"))


def _reference_sources(dirs: list[Path], work: Path) -> None:
    """The items as the modules of one crate, in WORK/cases."""
    from . import batch

    progs = []
    for k, d in enumerate(dirs):
        p = work / "src" / f"p{k}.rt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("#![dialect(Rust)] " + re.sub(r"\Afn main", "pub fn main", (d / "case.rs").read_text()))  # on one line: a case may print its line
        progs.append(p)
    batch.generate(progs, work / "helpers", work)


def run_reference(dirs: list[Path], work: Path) -> list[dict]:
    """The items about the reference compiler: one stage0 batch, R against the C outcome in each meta.json."""
    from . import build_r

    _reference_sources(dirs, work)
    return record_reference(dirs, work, build_r.build(work, work / "work", jobs=8, job_memory=4))


def names_refusal(d: Path, template: Path, work: Path, timeout: float = 600) -> str | None:
    """Why stage0 can't name one item, or None if it can. A form that it can't name refuses the whole crate, so the item
    runs alone, up to the MIR. `template` is the WORK of an earlier batch: stage0 keeps the library's steps in it."""
    import os
    import signal
    import subprocess
    import time

    from . import batch, build_r

    _reference_sources([d], work)
    w = work / "work"
    build_r.seed(template, w)
    crates = batch.crates_file(build_r.RATTLE_DIR / "library", build_r.H / "helpers" / "declared" / "lib.rt", work)
    err = work / "stderr"
    with build_r.starting(w), err.open("w") as f:
        p = subprocess.Popen(["bash", str(build_r.STAGE0), "--unproved", str(crates), str(work / "program_r")], cwd=work, stdout=subprocess.DEVNULL, stderr=f,
                             start_new_session=True, env={**os.environ, "WORK": str(w), "JOBS": "1", "JOB_MEMORY": "8", "ANTT": str(build_r.ANTT)})
        end = time.monotonic() + timeout
        try:
            while p.poll() is None and not (w / "Crate_cases").exists() and time.monotonic() < end:
                time.sleep(0.2)
        finally:
            named = (w / "Crate_cases").exists()
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
    if named:
        return None
    text = err.read_text()
    found = re.search(r"names: cases\n(?s:.*)Failures\.(\w+(?: \"[^\"]*\")?)", text)
    if not found:
        raise RuntimeError(f"{d.name}: stage0 ended before the MIR, and not in the names of the case: {text[-400:]}")
    meta = json.loads((d / "meta.json").read_text())
    meta["outcomes"]["R"] = {"refused": "names: " + found[1]}
    meta["detected_by"] = [x for x in meta["detected_by"] if x != "R≠C"] + ([] if meta["outcomes"]["C"].get("refused") else ["R≠C"])
    meta["status"] = "reproduced" if meta["expected_detection"] in meta["detected_by"] else "not-reproduced"
    (d / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
    return found[1]


def record_reference(dirs: list[Path], work: Path, res: dict) -> list[dict]:
    """Judge a built batch. If it made no program, an item that lost a function has its answer (stage0 refuses it), and the
    others wait. A refusal shows the documented fault only if its reason matches the item's `expected_refusal`."""
    from . import batch, execute

    out = []
    for k, d in enumerate(dirs):
        meta = json.loads((d / "meta.json").read_text())
        skipped = [l for l in res["skipped_cases"] if f"cases::case{k}::" in l]
        refused = [l for l in skipped if f"cases::case{k}::main:" in l] or (skipped if res["rc"] != 0 else [])
        if refused:
            r = {"refused": refused[0].split(" ", 2)[2]}
        elif res["rc"] != 0:
            r = {"refused": "stage0: " + res["stderr"][-300:]}
        else:
            r = execute.run_binary(work / "program_r", batch.selector(k), timeout=120)
        c = meta["outcomes"]["C"]
        differs = key({**r, "stdout_sha256": None}) != key({**c, "stdout_sha256": None}) or r.get("stdout_excerpt", "") != c.get("stdout_excerpt", "")
        if refused:
            why = meta.get("expected_refusal")
            differs = differs and bool(why) and any(re.search(why, l.split(": ", 1)[1]) for l in skipped)
        meta["outcomes"]["R"] = {x: r[x] for x in ("status", "signal", "stdout_excerpt", "refused") if r.get(x) is not None} | ({"skipped": skipped[:3]} if skipped else {})
        if res["rc"] == 0 or refused:  # a failed batch says nothing about an item that it doesn't name
            meta["detected_by"] = [x for x in meta["detected_by"] if x != "R≠C"] + (["R≠C"] if differs else [])
            meta["status"] = "reproduced" if meta["expected_detection"] in meta["detected_by"] else "not-reproduced"
        (d / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
        out.append(meta)
    return out


def run_item(d: Path, work: Path) -> dict:
    """Build and run one item through C (`rattle build --unproved`) and X (rustc on `case.twin.rs`), sandboxed runs.
    Fills meta.json: status (reproduced | not-reproduced | not-expressible | todo) and detected_by."""
    import subprocess

    from . import build_c, execute

    meta = json.loads((d / "meta.json").read_text())
    if meta.get("not_expressible"):
        meta.update(status="not-expressible", detected_by=[])
        (d / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
        return meta
    case = d / "case.rt" if (d / "case.rt").exists() else d / "case.rs"  # Rattle's own dialect, or its Rust dialect
    if not case.exists():
        return meta
    w = work / meta["kfb_id"]
    w.mkdir(parents=True, exist_ok=True)
    stdin = (d / "stdin").read_bytes() if (d / "stdin").exists() else b""
    out = {}
    dep = d / "dep.rs"  # an optional second crate, `dep`
    if dep.exists():
        libs = ",".join(build_c.LIBS)
        r = subprocess.run([str(build_c.RATTLE), "build", "--crate-name", "kfb", "--output", str(w / "c"), "--unproved", *build_c.LC,
                            *build_c.library_args(), f"dep={dep},{libs}", f"kfb={case},dep,{libs}"], capture_output=True, text=True)
    else:
        r = build_c.build(case, w / "c", crate="kfb", edition=meta.get("edition"))
    out["C"] = execute.run_binary(w / "c", stdin) if r.returncode == 0 else {"refused": r.stderr.strip().splitlines()[0][:300] if r.stderr.strip() else "refused"}
    twin = d / "case.twin.rs"
    if not twin.exists() and meta.get("twin", "auto") == "auto":
        twin = w / "case.twin.rs"
        twin.write_text(make_twin(case.read_text()))
    if twin.exists():
        extern = []
        if dep.exists():
            subprocess.run(["rustc", "-O", "--edition", "2024", "--crate-type", "lib", "--crate-name", "dep", "-o", str(w / "libdep.rlib"), str(dep)],
                           capture_output=True, check=True)
            extern = ["--extern", f"dep={w / 'libdep.rlib'}"]
        r = subprocess.run(["rustc", *extern, "-O", "-C", "overflow-checks=on", "--edition", meta.get("edition", "2024"), "--crate-name", "twin", "-o", str(w / "x"), str(twin)], capture_output=True, text=True)
        out["X"] = execute.run_binary(w / "x", stdin) if r.returncode == 0 else {"refused": r.stderr.strip()[:300]}
    det = []
    if "X" in out and not out["C"].get("refused") and not out["X"].get("refused"):
        if key(out["C"]) != key(out["X"]):
            det.append("C≠X")
    if out["C"].get("refused") and not out.get("X", {}).get("refused"):
        det.append("C-refuses")
    if "X" in out and out["X"].get("refused") and not out["C"].get("refused"):
        det.append("X-refuses")  # Rattle accepts and runs what rustc rejects
    exp = meta.get("expected_detection")
    meta.update(detected_by=det, outcomes={k: {kk: v.get(kk) for kk in ("status", "signal", "stdout_excerpt", "refused") if v.get(kk) is not None} for k, v in out.items()},
                status="reproduced" if exp and exp in det else "todo" if exp == "R≠C" else "not-reproduced")  # R: see run_reference
    (d / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
    return meta


def run(root: Path | None = None, work: Path | None = None, only: str | None = None) -> list[dict]:
    from rattle_lab.paths import DATA

    root = root or REPO / "kfb" / "items"
    work = work or DATA / "scratch" / "tr-kfb"
    return [run_item(d, work) for d in sorted(root.iterdir()) if (only is None or only in d.name)]


if __name__ == "__main__":  # python -m twinrattle.kfb WORK KFB-R01 KFB-R02 …: the reference batch
    import sys

    for m in run_reference([REPO / "kfb" / "items" / x for x in sys.argv[2:]], Path(sys.argv[1])):
        print(m["kfb_id"], m["status"], json.dumps(m["outcomes"], ensure_ascii=False)[:300])
