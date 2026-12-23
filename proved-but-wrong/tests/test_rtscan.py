"""PB-T004 golden test: the scanner over all rattle/rattle/tests/programs/**/*.rt."""
import re
from pathlib import Path

from pbw import rtscan

RATTLE = Path(__file__).resolve().parents[3] / "rattle" / "rattle"
INLINE = re.compile(r"\|[^|\n]*\|?\s*(->\s*\S+\s*)?(requires|ensures|spec|panics_only_if|total_if|always|canceled)\b[^\n]*\{")


def test_programs_match_grep_where_exact():
    files = sorted((RATTLE / "tests" / "programs").rglob("*.rt"))
    assert len(files) > 150
    scanned = grep = 0
    for f in files:
        src = f.read_text(errors="replace")
        items = rtscan.scan_text(src, str(f))  # must not crash
        if INLINE.search(src):
            continue  # grep is not exact on one-line closures with clauses
        scanned += sum(len(i.clauses) for i in items)
        grep += rtscan.grep_baseline(src)
    assert grep > 500
    assert abs(scanned - grep) <= 0.01 * grep, (scanned, grep)


def test_library_no_crash():
    n = 0
    for f in (RATTLE / "library").rglob("*.rt"):
        n += len(rtscan.scan_text(f.read_text(errors="replace"), str(f)))
    assert n > 1000


def test_shapes():
    src = '''
#[total]
pub fn find(items: &[u32], key: u32) -> Option<usize>
    ensures hit { (i : ℕ) → result ≡ Some i → item_at items.now i ≡ Some key }
    ensures miss { result ≡ None → (i : ℕ) → item_at items.now i ≢ Some key }
{
    let s = "requires { fake }"; // ensures { fake }
    let c = 'x'; let l: &'a u8 = &0;
    let f = |y: u8| -> u8 requires { y ≡ 2 } ensures { result ≡ y } { y };
    None
}
impl Stack for Vec<u8> {
    fn push(&mut self, x: u8) requires* { specs.ok } ;
}
'''
    items = rtscan.scan_text(src)
    by = {i.item_path: i for i in items}
    f = by["find"]
    assert f.marks == ["total"] and [c.name for c in f.clauses] == ["hit", "miss"]
    assert f.ret == "Option<usize>" and "key: u32" in f.params
    clos = [i for i in items if i.name.startswith("closure@")]
    assert len(clos) == 1 and [c.kind for c in clos[0].clauses] == ["requires", "ensures"]
    assert by["Vec::push"].clauses[0].star


def test_array_type_inside_generic_return_keeps_the_body():
    """RL-T033 dogfood: `-> Option<Vec<[u8; 8]>>` was read as a body-less declaration (the `;` of the array type)."""
    from pbw import rtscan
    src = "#[total]\npub fn names(n: usize) -> Option<Vec<[u8; 8]>> {\n    None\n}\n"
    items = [i for i in rtscan.scan_text(src, "x.rt") if i.name == "names"]
    assert items and items[0].body == (2, 4)


def test_a_superscript_digit_in_a_clause_is_no_number():
    toks = rtscan.tokenize("ensures { x² ≡ ₂y }")
    assert "²" in [t.text for t in toks]
