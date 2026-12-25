"""TR-T021: the `random-whole` / `random-topic` sources — Rattle's own generator (`//tests/random:random_program`).

A topic's output is 100 small cases in the Rust dialect over `support.rt`; most generated lines are wrong, so, as the
generator's README says, the lines a compiler refuses are blanked until it accepts the rest. Both programs come from
one base: C (Rattle) reads each line up to `// twin:`, X (rustc) reads what follows it, and a line either compiler
refuses is blanked in the base, so the two programs differ only by the twin spellings."""
import re
import subprocess
import tempfile
from pathlib import Path

from rattle_lab import sandbox

from . import build_c, execute

RATTLE_DIR = build_c.RATTLE_DIR
GENERATOR = RATTLE_DIR / "bazel-bin" / "tests" / "random" / "random_program"
SUPPORT = RATTLE_DIR / "tests" / "random" / "support.rt"
TWIN = "// twin:"


def generate(seed: int, topic: str | None = None) -> str:
    """The generator's output for a seed (and a topic): the same seed gives the same bytes."""
    args = [str(GENERATOR), str(seed)] + ([topic] if topic else [])
    text = subprocess.run(args, capture_output=True, check=True, timeout=120).stdout.decode()
    return arc_twins(text) if topic == "threads" else text


def arc_twins(text: str) -> str:
    """`Arc == Arc` in the `threads` topic: std skips `eq` when both point to one allocation and T: Eq (sync.rs,
    ArcEqIdent), Rattle's library always calls it, and `Loud::eq` logs. Both are allowed, so X compares the contents."""
    return re.sub(r"^(\s*)show\(&\(([abc])==([abc])\)\);\s*$", r"\1show(&(\2==\3)); // twin: show(&(*\2==*\3));", text, flags=re.M)


# A named impl (`pub impl Base for P as A { … }`) is Rattle's own syntax. In the twin each name is a type that wraps `P`
# (the `named` topic's `// twin:` lines declare it, and forward the traits the name lacks), so the impl itself becomes
# one of the wrapper: `impl Base for A { … }`, and `impl<T: …> Base for T as R` becomes `impl<T: …> Base for R<T>`.
NAMED_IMPL = re.compile(r"\b(?:pub\s+)?impl\b(<[^{}]*?>)?\s+([^{};]+?)\s+for\s+(\w+)\s+as\s+([A-Z]\w*)(?=\s*\{)")


def _wrapper_impl(m: re.Match) -> str:
    generics, trait, subject, name = m.group(1) or "", m.group(2), m.group(3), m.group(4)
    return f"impl{generics} {trait} for {name}{f'<{subject}>' if generics else ''}"


# rustc -O folds `powi` of constants exactly, and its own run-time `powi` differs (powi's precision is unspecified).
POWI = """
pub trait PowiAtRunTime { fn powi_at_run_time(self, n: i32) -> Self; }
impl PowiAtRunTime for f32 { #[inline(never)] fn powi_at_run_time(self, n: i32) -> f32 { use std::hint::black_box as b; b(self).powi(b(n)) } }
impl PowiAtRunTime for f64 { #[inline(never)] fn powi_at_run_time(self, n: i32) -> f64 { use std::hint::black_box as b; b(self).powi(b(n)) } }
"""


def spell(base: list[str], side: str) -> list[str]:
    """C keeps each line up to `// twin:`; X keeps what follows it (a whole-line twin adds a line only X has), and X
    spells a named impl as an impl of its wrapper type."""
    out = []
    for line in base:
        if TWIN in line:
            code, alt = line.split(TWIN, 1)
            out.append(code.rstrip() if side == "C" else alt.strip())
        else:
            out.append(NAMED_IMPL.sub(_wrapper_impl, line) if side == "X" else line)
    return [l.replace(".powi(", ".powi_at_run_time(") for l in out] if side == "X" else out


def program(base: list[str], side: str) -> tuple[str, int, str, int]:
    """The whole crate, the line where the generated text starts, and main with its first line (1-based)."""
    cases = _cases(base)
    # A `.rs` root is in the Rust dialect already, for Rattle as for rustc.
    head = "" if side == "C" else "#![allow(warnings)]\n"  # `support` is a crate of its own: `use support::*`
    main = "\nfn main() {\n" + "".join(f"    {c}::run();\n" for c in cases) + "}\n"
    body = "\n".join(spell(base, side))
    first = head.count("\n") + 1
    return head + body + main, first, main, first + body.count("\n") + 1


def _error_lines(stderr: str, path: Path) -> set[int]:
    """1-based lines of the crate that the compiler blames."""
    pat = r"(?:" + re.escape(str(path)) + "|" + re.escape(path.name) + r"):(\d+):\d+"
    return {int(m.group(1)) for m in re.finditer(pat, stderr)}


def _balance(line: str) -> int:
    code = line.split("//", 1)[0]
    return code.count("{") - code.count("}")


def _top_spans(base: list[str]) -> list[tuple[int, int]]:
    """The base's top-level modules as [start, end] line spans (generated modules open and close on their own lines)."""
    spans, depth, start = [], 0, None
    for i, line in enumerate(base):
        if depth == 0 and _balance(line) > 0:
            start = i
        depth += _balance(line)
        if start is not None and depth <= 0:
            spans.append((start, i))
            start, depth = None, 0
    return spans


def _blank(base: list[str], bad_crate_lines: set[int], first: int, main_text: str, main_first: int) -> bool:
    """Blank what the compiler blamed: a self-contained line alone; a line that opens or closes a block, or a
    `caseN::run()` call in main, takes its whole top-level module with it. Returns whether anything changed."""
    spans = _top_spans(base)
    changed = False
    for n in sorted(bad_crate_lines):
        i = n - first
        if 0 <= i < len(base):
            if not base[i].strip():
                continue
            if _balance(base[i]) != 0:
                for s, e in spans:
                    if s <= i <= e:
                        for k in range(s, e + 1):
                            base[k] = ""
                        changed = True
                        break
            else:
                base[i] = ""
                changed = True
        elif n >= main_first:
            line = main_text.splitlines()[n - main_first] if n - main_first < len(main_text.splitlines()) else ""
            m = re.search(r"(case\d+)::run", line)
            if m:
                for s, e in spans:
                    if re.search(r"\bmod " + m.group(1) + r"\b", base[s]):
                        for k in range(s, e + 1):
                            base[k] = ""
                        changed = True
    return changed


def build(side: str, src: Path, out: Path) -> subprocess.CompletedProcess:
    """C: `rattle build` of the crate over the crate `support` (support.rt). X: rustc, `support` as an rlib."""
    support = src.parent / "support.rs"
    if not support.exists():
        support.write_text("\n".join(l for l in SUPPORT.read_text().splitlines() if not l.startswith("#![dialect")) + "\n" + POWI)
    if side == "C":
        libs = ",".join(build_c.LIBS)
        return subprocess.run([str(build_c.RATTLE), "build", "--crate-name", "random", "--output", str(out), "--unproved",
                               *build_c.LC, *build_c.library_args(), f"support={SUPPORT},{libs}",
                               f"random={src},support,{libs}"], capture_output=True, text=True)
    rlib = src.parent / "libsupport.rlib"
    if not rlib.exists():
        r = subprocess.run(["rustc", "-O", "--edition", "2024", "--crate-type", "lib", "--crate-name", "support",
                            "-o", str(rlib), str(support)], capture_output=True, text=True)
        if r.returncode != 0:
            return r
    return subprocess.run(["rustc", "-O", "-C", "overflow-checks=on", "--edition", "2024", "--crate-name", "twin", "--extern", f"support={rlib}",
                           "-o", str(out), str(src)], capture_output=True, text=True)


def normalize(text: str) -> list[str]:
    """One construct per line: a module's opening line `mod caseN { use …; pub fn run() {` becomes `mod caseN {`, its
    imports, and `pub fn run() {`, so blaming an import blanks the import, not the module."""
    out = []
    for line in text.splitlines():
        m = re.match(r"^(\s*(?:pub )?mod \w+ \{)(.*)$", line)
        if not m:
            out.append(line)
            continue
        out.append(m.group(1))
        rest = m.group(2).strip()
        run = re.search(r"(pub fn run\(\) \{)\s*$", rest)
        if run:
            if rest[:run.start()].strip():
                out.append(rest[:run.start()].strip())
            out.append(run.group(1))
        elif rest:
            out.append(rest)
    return out


def _cases(base: list[str]) -> list[str]:
    return sorted(set(re.findall(r"\bmod (case\d+)\b", "\n".join(base))), key=lambda c: int(c[4:]))


def probe(base: list[str], to: str = "/work/panicked") -> str:
    """The twin with a main that runs every case even if some panic, and writes the names of those to `to`."""
    calls = "".join(f'    if std::panic::catch_unwind(|| {c}::run()).is_err() {{ bad.push("{c}") }}\n' for c in _cases(base))
    return ("#![allow(warnings)]\n" + "\n".join(spell(base, "X")) + "\nfn main() {\n    let mut bad: Vec<&str> = Vec::new();\n"
            + calls + f'    std::fs::write("{to}", bad.join(" ")).unwrap();\n}}\n')


def without_cases(base: list[str], names: set[str]) -> list[str]:
    out = list(base)
    for s, e in _top_spans(base):
        m = re.search(r"\bmod (case\d+)\b", base[s])
        if m and m.group(1) in names:
            out[s:e + 1] = [""] * (e + 1 - s)
    return out


def _panicking(base: list[str], work: Path) -> set[str]:
    src = work / "probe.rs"
    here = work.resolve() / "panicked"
    src.write_text(probe(base, str(here)) if execute.IN_DOCKER else probe(base))
    if build("X", src, work / "probe").returncode != 0:
        return set()
    if execute.IN_DOCKER:  # one sandbox is around us already
        subprocess.run([str((work / "probe").resolve())], capture_output=True, timeout=120)
        return set(here.read_text().split()) if here.exists() else set()
    scratch = Path(tempfile.mkdtemp(prefix="tr-probe-"))
    subprocess.run(sandbox.build([str((work / "probe").resolve())], scratch, mem_gib=4, ro=[work.resolve()]),
                   capture_output=True, timeout=120)
    f = scratch / "panicked"
    return set(f.read_text().split()) if f.exists() else set()


def _set_aside_panics(result: dict, work: Path) -> dict:
    """The first panic ends a program and hides its other cases, and it looks different by design: Rattle traps
    (SIGILL), rustc exits with 101. So where X panics, C has to trap too (`panic_agrees`; else the two programs stay as
    they are, a divergence), and then both are built again without the cases that panic."""
    if execute.run_binary(work / "x", b"")["status"] != 101:
        return result
    names = _panicking(result["base"], work)
    result |= {"panicked": sorted(names), "panic_agrees": execute.run_binary(work / "c", b"")["signal"] == 4}
    if not names or not result["panic_agrees"]:
        return result
    base = without_cases(result["base"], names)
    for side in ("C", "X"):
        src = work / ("random.rs" if side == "C" else "twin.rs")
        src.write_text(program(base, side)[0])
        res = build(side, src, work / side.lower())
        if res.returncode != 0:
            return result | {"ok": False, "side": side, "error": res.stderr[-600:]}
    return result | {"base": base, "cases": len(_cases(base))}


def prune(text: str, work: Path, rounds: int = 3000) -> dict:
    """Blank refused lines until both C and X build; returns the base, both binaries and the rounds taken."""
    work.mkdir(parents=True, exist_ok=True)
    base = normalize(text)
    for r in range(rounds):
        changed = False
        for side in ("C", "X"):
            src = work / ("random.rs" if side == "C" else "twin.rs")
            body, first, main, main_first = program(base, side)
            src.write_text(body)
            res = build(side, src, work / side.lower())
            if res.returncode != 0:
                if not _blank(base, _error_lines(res.stderr, src), first, main, main_first):
                    return {"ok": False, "side": side, "error": res.stderr[-600:], "rounds": r, "base": base}
                changed = True
                break
        if not changed:
            return _set_aside_panics({"ok": True, "rounds": r, "base": base, "kept": sum(1 for l in base if l.strip()),
                                      "cases": len(_cases(base))}, work)
    return {"ok": False, "side": "both", "error": "too many rounds", "rounds": rounds, "base": base}
