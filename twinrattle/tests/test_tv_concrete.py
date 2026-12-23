import importlib.util
from pathlib import Path

import pytest

s = importlib.util.spec_from_file_location("tv_concrete", Path(__file__).parents[1] / "tv" / "concrete.py")
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)
NONE = 'repr = record {orders = nil; discriminants = nil; tag = none; align = 1; valid = none; }; hides_niche = false; }'
PAIR = 'record {generics = record {parameter_count = 2; terms = nil; }; variants = ((cons ((cons (generic 0)) ((cons (generic 1)) nil))) nil); ' + NONE
SHAPE = 'record {generics = record {parameter_count = 0; terms = nil; }; variants = ((cons nil) ((cons ((cons ("M.int" "M.u32")) nil)) nil)); ' + NONE


def test_curried_text_becomes_flat():
    assert m.parse('(("T.cons" ("S.int" "S.u8")) "T.nil")') == ["cons", ["int", "u8"], "nil"] and m.items(m.parse("((cons 0) ((cons 1) nil))")) == ["0", "1"]


def test_a_tuple_takes_its_fields_from_its_arguments():
    t = m.Types({7: PAIR})
    env = t.environment("generics = record {parameter_count = 0; terms = ((cons (type_term usize)) ((cons (type_term bool)) ((cons ((named_term 7) ((cons 0) ((cons 1) nil)))) nil))); }")
    c = t.of(["generic", "2"], env)
    assert [v for v, _ in t.values(c)] == [f"(aggregate {t.text(c)} 0 (next_value (int M.u64 @) (next_value (bool {b}) no_values)))" for b in ("true", "false")] and t.used == {7}


def test_an_enum_has_a_form_for_each_variant():
    t = m.Types({8: SHAPE})
    assert [ks for _, ks in t.values(("instance", 8, ()))] == [(), (("int", "u32"),)]


def test_what_is_not_covered_says_so():
    with pytest.raises(m.Unsupported):
        m.Types({8: SHAPE.replace("valid = none", "valid = some (1, 5)")}).values(("instance", 8, ()))
    with pytest.raises(m.Unsupported):
        m.Types({7: PAIR}).environment(PAIR)


def test_both_sides_definitions_are_compared():
    end = NONE.replace("nil", "[]")
    ref = "record {generics = record {parameter_count = 0; terms = M.type_term (M.int M.u32) ∷ M.named_term 5 [] ∷ []}; variants = [] ∷ (M.generic 0 ∷ M.generic 1 ∷ []) ∷ []; " + end
    comp = "record {generics = record {parameter_count = 0; terms = ((cons ((named_term 99) nil)) nil); }; variants = ((cons nil) ((cons ((cons (int u32)) ((cons (generic 0)) nil))) nil)); " + NONE
    same = lambda i: i
    assert m.shape(ref, {5: 99}.get) == m.shape(comp, same) and m.shape(ref, {5: 98}.get) != m.shape(comp, same)
    assert m.shape(ref.replace("parameter_count = 0", "parameter_count = 1"), {5: 99}.get) != m.shape(comp, same)
