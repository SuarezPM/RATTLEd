"""PB-T028: mutant generation on rattle's separate/ crates, deterministic under the seed."""
from pathlib import Path

from pbw import mutate

R = Path(__file__).resolve().parents[3] / "rattle/rattle/tests/programs/separate"


def all_mutants():
    out = []
    for f in sorted(R.glob("*/src/*.rt")):
        src = f.read_text()
        for m in mutate.candidates(src, str(f.relative_to(R))):
            assert m.apply(src) != src and m.diff(src)
            out.append(m)
    return out


def test_ten_deterministic():
    ms = all_mutants()
    a = mutate.select(ms, 10, 20261219)
    b = mutate.select(all_mutants(), 10, 20261219)
    assert len(a) == 10 and [m.mutant_id for m in a] == [m.mutant_id for m in b]
    assert {m.op for m in ms} >= {"AOR", "ROR", "CRP", "COR", "RVR", "SDL"}


def test_never_inside_clauses():
    src = "fn f(x: u8) -> u8\n    ensures { result ≡ x + 1 }\n{\n    x + 1\n}\n"
    ms = mutate.candidates(src)
    assert all(m.line >= 4 for m in ms) and any(m.op == "AOR" for m in ms)


def test_branch_swap_of_max_exists():
    src = (R / "a/src/lib.rt").read_text()
    assert any(m.op == "ROR" and m.item_path == "max" for m in mutate.candidates(src, "a/src/lib.rt"))


def test_rvr_returns_a_parameter():
    """Classic return-value mutant: the tail becomes a parameter of the result's type (survives a weak `x ≤ result`)."""
    src = "#[total]\npub fn larger(x: u8, y: u8) -> u8\n    ensures { x ≤ result }\n{\n    if x < y { y } else { x }\n}\n"
    reps = {m.replacement for m in mutate.candidates(src, "lib.rt") if m.op == "RVR"}
    assert {"x", "y"} <= reps


def test_crp_suffix_with_digits():
    src = "#[total]\npub fn f(x: u16) -> u16\n    ensures { result ≡ x }\n{\n    let k = 16u16;\n    x + k - 16u16\n}\n"
    reps = {m.replacement for m in mutate.candidates(src, "lib.rt") if m.op == "CRP"}
    assert "17u16" in reps and "15u16" in reps
