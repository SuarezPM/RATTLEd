import importlib.util
from pathlib import Path

s = importlib.util.spec_from_file_location("tv_match", Path(__file__).parents[1] / "tv" / "match.py")
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)

T = lambda path, text="record {}": ["TypeDefinition", path, text, []]
F = lambda path: ["Function", path, "record {}", []]


def impl(path, trait, types, ms, quoted):
    named = "".join(f'("M.named_term" {t})' if quoted else f"M.named_term {t} []" for t in types)
    return ["Impl", path, f"record {{trait = {trait}; {named}; methods = {ms}}}", [*types, *ms]]


def test_paths_of_both_sides_become_alike():
    c = m.common
    assert c("a::impl-Drop-for-T::drop") == c("a::T::impl-Drop::drop") == "a::_::drop" and c("a::f::promoted-2") == "a::f" and c("a::f::future::impl-Future::poll") == "a::f::_::poll"


def test_impls_in_one_module_are_told_apart_by_trait_and_type():
    """By order alone, `Bin`'s drop was once paired with that of `Sets`."""
    comp = {1: T("a::Bin"), 2: T("a::Sets"), 3: impl("a::Bin::impl-Drop", 9, [1], [5], True), 4: impl("a::impl-Drop-for-Sets", 9, [2], [6], True), 5: F("a::Bin::impl-Drop::drop"), 6: F("a::impl-Drop-for-Sets::drop"),
            7: impl("a::impl-Sink-for-Bin", 8, [1], [], True)}
    ref = {10: T("a::Sets"), 11: impl("a::_", 90, [10], [12], False), 12: F("a::_::drop"), 13: T("a::Bin"), 14: impl("a::_", 80, [13], [], False), 15: impl("a::_", 90, [13], [16], False), 16: F("a::_::drop")}
    phi, how = m.match(comp, ref, {90: "core::ops::Drop", 80: "a::Sink"})
    assert phi == {1: 13, 2: 10, 3: 15, 4: 11, 5: 16, 6: 12, 7: 14} and set(how.values()) == {"path", "header", "impl"}


def test_what_cannot_be_told_apart_stays_unpaired():
    phi, _ = m.match({1: F("a::_::f"), 2: F("a::impl-X::f")}, {3: F("a::_::f"), 4: F("a::_::f")}, {})
    assert not phi and m.explain(F("a::g"), 1, "compiler") is None


def test_a_tuples_size_is_in_the_references_id():
    t = lambda n: "record {generics = record {parameter_count = %d; terms = nil; }; variants = (cons %s nil); repr = record {}}" % (n, " ".join(f"(generic {k})" for k in range(n)))
    comp = {1: ["TypeDefinition", "generated_ab", t(2), []]}
    assert m.match(comp, {}, {}, frozenset({m.TUPLES + 2}))[0] == {1: m.TUPLES + 2} and not m.match(comp, {}, {}, frozenset({m.TUPLES + 3}))[0]
    assert m.tuple_size(t(2).replace("generic 1", "generic 0")) is None


def test_a_method_without_a_definition_on_one_side_is_left_out():
    comp = {1: T("a::Bin"), 2: impl("a::impl-Tr-for-Bin", 9, [1], [3], True), 3: F("a::impl-Tr-for-Bin::m")}
    ref = {10: T("a::Bin"), 11: impl("a::_", 90, [10], [12], False)}
    assert m.match(comp, ref, {90: "a::Tr"})[0] == {1: 10, 2: 11}


def test_texts_of_a_function_pair_by_what_they_hold():
    """The compiler names them `f::string-0`, and the reference after `f` alone. By order, two could be swapped."""
    s = lambda path, *bytes_: ["Static", path, "record {id = 1; terms = x; initial = " + " ".join(f"scalar_constant (int u8) {b}" for b in bytes_) + "; }", []]
    comp = {1: s("a::impl-T::f::string-0", 104, 105), 2: s("a::impl-T::f::string-1", 98), 3: s("a::impl-T::f::string-2", 98), 4: s("a::impl-T::f::promoted-0", 7)}
    ref = {11: s("a::_::f", 98), 12: s("a::_::f", 98), 13: s("a::_::f", 104, 105), 14: s("a::_::f", 8)}
    phi, how = m.match(comp, ref, {})
    assert phi == {1: 13, 2: 11, 3: 12} and set(how.values()) == {"content"}
