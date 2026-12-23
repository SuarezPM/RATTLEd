from pathlib import Path

from pbw import anttlex, buildfile

ROOT = Path(__file__).resolve().parents[3]


def test_spaces_matter():
    # From the antt skill, "Habits to drop": `a+b` is one name, `[1` is not a bracket form.
    assert anttlex.tokens("a+b") == ["a+b"]
    assert anttlex.tokens("a + b") == ["a", "+", "b"]
    assert anttlex.tokens("x∷[]") == ["x∷", "[", "]"]
    assert anttlex.tokens("[ 1, 2 ]") == ["[", "1", ",", "2", "]"]
    assert anttlex.tokens("length-append xs") == ["length-append", "xs"]
    assert anttlex.tokens("λ x. e -- comment") == ["λ", "x.", "e"]
    assert anttlex.glued_operator("a+b") == "+"
    assert anttlex.glued_operator("x∷xs") == "∷"
    assert anttlex.glued_operator("length-append") is None
    assert anttlex.glued_operator("≡") is None


def test_bob_build():
    rules = {r.name: r for r in buildfile.parse_file(ROOT / "bob" / "BUILD.bazel")}
    assert rules["bob_with_symbols"].proved == "False"
    assert rules["bob_proved"].proved == "default"
    assert rules["bob_with_symbols"].attrs["whole_program"] == "True"
