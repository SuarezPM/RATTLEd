"""PB-T012…T016: one positive and one negative fixture per detector."""
from pathlib import Path

import pytest

from pbw import buildfile
from pbw.lint import detectors

HEAD = "#![targets(\"x86_64-linux\")]\nconst LIMIT: u8 = 9;\nenum Hue { Warm, Cold }\n"


def crate(tmp_path: Path, src: str, specs: dict | None = None, readme: str = "", build: str = "") -> list[dict]:
    (tmp_path / "src").mkdir(exist_ok=True)
    (tmp_path / "src" / "lib.rt").write_text(HEAD + src)
    for rel, text in (specs or {}).items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    if build:
        (tmp_path / "BUILD.bazel").write_text(build)
    c = detectors.load_crate(tmp_path)
    return detectors.lint_crate(c, "ce:test@000000000000", readme, buildfile.parse_tree(tmp_path))


def ids(obs):
    return {o["result"]["detector"] for o in obs}


CASES = [
    ("D01", "fn f(x: u8) -> Option<u8>\n    ensures { elim result [ Some LIMIT ↦ ⊤ | None ↦ ⊥ ] }\n{ Some(x) }\n",
            "fn f(x: u8) -> Option<u8>\n    ensures { result ≡ Some types.LIMIT }\n{ Some(x) }\n"),
    ("D02", "fn f(h: &Hue) -> bool\n    ensures { elim h.now [ Warm ↦ result ≡ true | _ ↦ ⊤ ] }\n{ true }\n",
            "fn f(h: &Hue) -> bool\n    ensures { result ≡ true }\n{ true }\n"),
    ("D03", "fn f(x: u8) -> Option<u8>\n    ensures { elim result [ Some 1u8 ↦ ⊤ | None ↦ ⊥ ] }\n{ Some(x) }\n",
            "fn f(x: u8) -> Option<u8>\n    ensures { result ≡ Some 1 }\n{ Some(x) }\n"),
    ("D04", "fn f(x: u8) -> (Hue, u8)\n    ensures { let (Hue::Warm , n) = result in n ≡ x }\n{ (Hue::Warm, x) }\n",
            "fn f(x: u8) -> (Hue, u8)\n    ensures { result.1 ≡ x }\n{ (Hue::Warm, x) }\n"),
    ("D04", "fn f(xs: &[u8]) -> usize\n    ensures { result ≡ length xs.now+1 }\n{ 0 }\n",
            "fn f(xs: &[u8]) -> usize\n    ensures { result ≡ length xs.now + 1 }\n{ 0 }\n"),
    ("D05", "use std::cmp::Ord as Ordered;\nfn f<T: Ordered>(x: T) -> T\n    ensures { T-Ordered ≡ T-Ordered }\n{ x }\n",
            "fn f<T: Ord>(x: T) -> T\n    ensures { result ≡ x }\n{ x }\n"),
    ("D06", "fn f(a: u8, b: u8) -> u8\n    ensures { result ≡ a - b }\n{ a - b }\n",
            "fn f(a: u8, b: u8) -> u8\n    ensures { result ≡ a + b }\n{ a + b }\n"),
    ("D08", "fn outer(n: u8) -> u8\n{\n    fn inner(x: u8) -> u8\n        ensures { result ≡ n }\n    { x }\n    inner(n)\n}\n",
            "fn outer(n: u8) -> u8\n{\n    fn inner(x: u8) -> u8\n        ensures { result ≡ x }\n    { x }\n    inner(n)\n}\n"),
    ("D09", "mod m { pub const K: u8 = 3; }\nfn f() -> u8\n    ensures { result ≡ types.K }\n{ m::K }\n",
            "fn f() -> u8\n    ensures { result ≡ types.LIMIT }\n{ LIMIT }\n"),
    ("D10", "fn f(x: u8) -> u8\n    ensures { (x : ℕ) → result ≤ x }\n{ 0 }\n",
            "fn f(x: u8) -> u8\n    ensures { (y : ℕ) → result ≤ y + x }\n{ 0 }\n"),
    ("D11", "fn f(v: &mut u8) -> u8\n    requires { v.new ≡ 0 }\n    ensures { result ≡ 1 }\n{ 1 }\n",
            "fn f(v: &mut u8) -> u8\n    requires { v.old ≡ 0 }\n    ensures { result ≡ 1 }\n{ 1 }\n"),
    ("D12", "fn f() -> u8\n    ensures { (it : types.Tally) × (result ≡ 1) }\n{ 1 }\n",
            "fn f() -> u8\n    ensures { result ≡ 1 }\n{ 1 }\n"),
    ("D13", "fn f() -> u8\n{\n    let c = |p: (u8, u8)| -> u8 requires { p.0 ≡ 1 } { 1 };\n    c((1, 2))\n}\n",
            "fn f() -> u8\n{\n    let c = |p: u8| -> u8 requires { p ≡ 1 } { 1 };\n    c(1)\n}\n"),
    ("D16", "fn f(c: &Cell<u8>) -> bool\n    ensures { c.now ≡ c.now }\n{ true }\n",
            "fn f(c: &u8) -> bool\n    ensures { result ≡ true }\n{ true }\n"),
    ("D17", "fn f() -> u8\n    ensures io { result ≡ 1 }\n{ 1 }\n",
            "fn f() -> u8\n    always io { specs.Own (λ calls. length calls ≤ 1) io.log }\n    ensures io { result ≡ 1 }\n{ 1 }\n"),
    ("D18", "#[total]\nfn f<T: Clone>(x: &T) -> T\n    ensures { result ≡ x.now }\n{ x.clone() }\n",
            "#[total]\nfn f(x: u8) -> u8\n    ensures { result ≡ x }\n{ x }\n"),
    ("D19", "fn f() -> u8\n    requires { levels ≡ 1 }\n    requires { levels ≡ 2 }\n    ensures { result ≡ 1 }\n{ 1 }\n",
            "fn f() -> u8\n    requires { levels ≡ 1 }\n    ensures { result ≡ 1 }\n{ 1 }\n"),
    ("D21", "fn f() -> u8\n    ensures { (s : types.S) → s.a < 256 }\n{ 1 }\n",
            "fn f() -> u8\n    ensures { result < 256 }\n{ 1 }\n"),
    ("D22", "fn f(t: (u8,)) -> u8\n    ensures { result ≡ t.0 }\n{ t.0 }\n",
            "fn f(t: (u8, u8)) -> u8\n    ensures { result ≡ t.0 }\n{ t.0 }\n"),
    ("D23", "fn f(x: u8) -> u8\n    ensures { rеsult ≡ x }\n{ x }\n",
            "fn f(x: u8) -> u8\n    ensures { result ≡ x }\n{ x }\n"),
    ("D25", "fn f(x: u8) -> u8\n    requires { x < 3 }\n    requires { x > 5 }\n    ensures { result ≡ 0 }\n{ 0 }\n",
            "fn f(x: u8) -> u8\n    requires { x < 3 }\n    requires { x > 1 }\n    ensures { result ≡ 0 }\n{ 0 }\n"),
    ("D26", "fn f(x: u8) -> u8\n    ensures { result ≡ result }\n{ x }\n",
            "fn f(x: u8) -> u8\n    ensures { result ≡ x }\n{ x }\n"),
    ("D27", "fn f(x: u8) -> u8\n    ensures { x ≤ 255 }\n{ x }\n",
            "fn f(x: u8) -> u8\n    ensures { result ≤ 255 }\n{ x }\n"),
]


@pytest.mark.parametrize("det,pos,neg", CASES, ids=[f"{c[0]}-{i}" for i, c in enumerate(CASES)])
def test_detector(tmp_path, det, pos, neg):
    (tmp_path / "p").mkdir()
    (tmp_path / "n").mkdir()
    assert det in ids(crate(tmp_path / "p", pos)), det
    assert det not in ids(crate(tmp_path / "n", neg)), det


def test_d07_d15_spec_files(tmp_path):
    (tmp_path / "p").mkdir()
    (tmp_path / "n").mkdir()
    pos = crate(tmp_path / "p", "fn f() -> u8 { 1 }\n", {"specs/Lib.antt": "pub mod std\nfrom std.Path use ◌≡◌\n", "specs/std.antt": "", "specs/Allows.antt": "main = no_effects\n"})
    neg = crate(tmp_path / "n", "fn f() -> u8 { 1 }\n", {"specs/Lib.antt": "from std.List use map\n", "specs/Allows.antt": "run = no_effects\n"})
    assert {"D07", "D15"} <= ids(pos) and not ({"D07", "D15"} & ids(neg))


def test_d14_spec_replaces_mark(tmp_path):
    (tmp_path / "p").mkdir()
    (tmp_path / "n").mkdir()
    spec = "fn f() -> u8\n    spec { λ run. requires run ensures }\n{ 1 }\n"
    pos = crate(tmp_path / "p", "#![total]\n" + spec)
    neg = crate(tmp_path / "n", "#![total]\n#[partial]\n" + spec)
    assert "D14" in ids(pos) and "D14" not in ids(neg)


def test_d24_comment_after_tab(tmp_path):
    (tmp_path / "p").mkdir()
    (tmp_path / "n").mkdir()
    assert "D24" in ids(crate(tmp_path / "p", "fn f() -> u8\n    ensures { result ≡ 1 }\t-- hidden\n{ 1 }\n"))
    assert "D24" not in ids(crate(tmp_path / "n", "fn f() -> u8\n    ensures { result ≡ 1 }\n{ 1 }\n"))


def test_d20_display(tmp_path):
    (tmp_path / "p").mkdir()
    src = "impl Display for S {\n    fn fmt(&self, f: &mut Formatter) -> Result\n        ensures { ⊤ }\n    { Ok(()) }\n}\n"
    assert "D20" in ids(crate(tmp_path / "p", src))


def test_d28_bob_overclaim(tmp_path):
    root = Path(__file__).resolve().parents[3] / "bob"
    c = detectors.load_crate(root)
    obs = detectors.lint_crate(c, "ce:bob@x", (root / "README.md").read_text(), buildfile.parse_tree(root))
    d28 = [o for o in obs if o["result"]["detector"] == "D28"]
    assert d28 and any("bob_with_symbols" in t for t in d28[0]["result"]["weak_targets"])


def test_d28_precision(tmp_path):
    """No D28 when the README discloses unproved parts, or when only auxiliary targets are unproved."""
    for name, build, readme, hit in (
        ("main", 'rattle_library(name = "lib", proved = False)\n', "A proved library.\n", True),
        ("disclosed", 'rattle_library(name = "lib", proved = False)\n', "Proved safe; `proved = false` until the proofs land.\n", False),
        ("aux", 'rattle_library(name = "lib")\nrattle_binary(name = "lib_bench", proved = False)\n', "A proved library.\n", False),
    ):
        d = tmp_path / name
        (d / "src").mkdir(parents=True)
        (d / "src" / "lib.rt").write_text("fn f() -> u8 { 1 }\n")
        (d / "BUILD.bazel").write_text(build)
        obs = detectors.lint_crate(detectors.load_crate(d), "ce:x@y", readme, buildfile.parse_tree(d))
        assert any(o["result"]["detector"] == "D28" for o in obs) == hit, name
