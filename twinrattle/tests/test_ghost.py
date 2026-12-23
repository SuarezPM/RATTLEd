"""TR-T040: what ghost.strip takes out, and that it leaves the code alone."""
import re

from twinrattle import ghost

flat = lambda s: re.sub(r"\s+", " ", s).strip()


def test_clauses_and_marks_go_and_the_body_stays():
    s = "#[total]\npub fn f(x: u8) -> u8\n    requires { x < 9 }\n    ensures big { result ≡ x + 1 }\n    ensures* { ⊤ }\n{\n    x + 1\n}\n"
    assert flat(ghost.strip(s)) == "pub fn f(x: u8) -> u8 { x + 1 }"


def test_a_trait_method_keeps_its_semicolon():
    s = "pub trait S {\n    ghost value: { Self → ℕ };\n    ghost d: { ℕ → ℕ } = { λ n. n };\n    fn score(&self) -> u8\n        ensures { result ≡ value self.now };\n}\n"
    assert flat(ghost.strip(s)) == "pub trait S { fn score(&self) -> u8 ; }"


def test_ghost_fields_members_parameters_and_blocks_go():
    s = "ghost { from std.List use map };\nstruct E { n: u8, ghost even: { n % 2 ≡ 0 }, }\nimpl V for E { ghost value = { λ it. it.n }; fn g() {} }\nfn h(a: u8, ghost limit: { ℕ }) { prove! { a ≡ a }; a; }"
    assert flat(ghost.strip(s)) == "struct E { n: u8, } impl V for E { fn g() {} } fn h(a: u8, ) { a; }"


def test_a_ghost_field_that_ends_a_struct_without_a_comma():
    assert flat(ghost.strip("struct E { n: u8, ghost even: { n ≡ 0 } }")) == "struct E { n: u8, }"


def test_a_public_ghost_member_goes_with_its_pub():
    assert flat(ghost.strip("trait K {\n    pub ghost of: { K };\n    pub(crate) ghost b = { ℕ };\n    pub fn f();\n}")) == "trait K { pub fn f(); }"


def test_other_attributes_strings_and_names_stay():
    s = '#[derive(Drop)]\n#[inline]\nfn ghost_count(ensures: u8) -> &\'static str { let total = "ensures { x } ghost y: { z },"; total }'
    assert ghost.strip(s) == s


def test_lines_stay_and_unconfined_stays():
    s = "#[unconfined]\n#[total]\nfn f()\n    ensures { ⊤ }\n{\n    g()\n}\n"
    out = ghost.strip(s)
    assert out.splitlines().index("    g()") == s.splitlines().index("    g()") and "#[unconfined]" in out and "total" not in out


def test_nothing_ghostly_is_left_in_the_official_programs():
    from pbw import rtscan
    from twinrattle.build_mir import RATTLE_DIR
    files = sorted((RATTLE_DIR / "tests" / "programs").rglob("*.rt"))
    assert len(files) > 50
    for f in files:
        out = ghost.strip(f.read_text())
        assert not any(t.kind == "ident" and t.text in ("ghost", "prove") for t in rtscan.tokenize(out)), f
        assert not any(i.clauses or set(i.marks) - {'unconfined'} for i in rtscan.scan_text(out)), f


def test_runs_of_different_bytes():
    a = bytes(40)
    b = bytearray(a)
    b[3] = b[9] = b[30] = 1
    assert ghost.runs(a, a) == [] and ghost.runs(a, bytes(b)) == [7, 1] and ghost.runs(a, a + b"x") == [-1]
