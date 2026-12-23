from twinrattle import execute, random_src


def test_twin_spelling_and_named_impls():
    base = ["pub impl Base for P as A { fn m(&self) -> u32 { 1 } }",
            "// twin: impl Sub for A { fn s(&self) -> u32 { 1 } }",
            "use crate::part1::A; type T = P; // twin: type T = A;",
            "show(&x);"]
    assert random_src.spell(base, "C") == [base[0], "", "use crate::part1::A; type T = P;", "show(&x);"]
    assert random_src.spell(base, "X") == ["impl Base for A { fn m(&self) -> u32 { 1 } }",
                                           "impl Sub for A { fn s(&self) -> u32 { 1 } }", "type T = A;", "show(&x);"]


def test_normalize_splits_module_openers():
    t = "mod case101 { use support::*; use crate::part101::*; pub fn run() { \nshow(&1);\n} }"
    assert random_src.normalize(t) == ["mod case101 {", "use support::*; use crate::part101::*;", "pub fn run() {", "show(&1);", "} }"]


def test_named_impl_without_a_twin_line_becomes_an_impl_of_its_wrapper():
    """Dropping it made the wrapper forward to P's own impl: C printed 1203, X 1192 (random-topic:named seed 1121)."""
    base = ["pub impl Wide for P as A { const K: u32 = 1203; } pub impl Eq for P as A {}",
            "pub impl<T: Base> Base for T as R { fn m(&self) -> u32 { T::m(self) } }",
            "impl Base for P { fn m(&self) -> u32 { 1 } }"]
    assert random_src.spell(base, "C") == base
    assert random_src.spell(base, "X") == ["impl Wide for A { const K: u32 = 1203; } impl Eq for A {}",
                                           "impl<T: Base> Base for R<T> { fn m(&self) -> u32 { T::m(self) } }", base[2]]


def test_arc_comparison_is_spelled_through_the_pointer_in_the_twin():
    """std's Arc skips `eq` for one allocation when T: Eq (sync.rs, ArcEqIdent); Rattle's calls it: the log differs."""
    assert random_src.arc_twins("show(&(c==a));\nx\n") == "show(&(c==a)); // twin: show(&(*c==*a));\nx\n"


def test_main_can_name_the_cases_that_panic():
    base = ["pub mod case1 {", "pub fn run() {}", "}", "pub mod case2 {", "pub fn run() {}", "}"]
    text = random_src.probe(base)
    assert "catch_unwind(|| case1::run())" in text and "catch_unwind(|| case2::run())" in text
    assert random_src.without_cases(base, {"case1"}) == ["", "", ""] + base[3:]


def test_panicking_cases_are_set_aside_and_the_rest_compared(tmp_path):
    r = random_src.prune(random_src.generate(1300, "numbers"), tmp_path)
    assert r["ok"] and r["panicked"] and r["panic_agrees"]
    c, x = (execute.run_binary(tmp_path / k, b"") for k in "cx")
    assert (c["status"], x["status"]) == (0, 0)


def test_powi_is_computed_at_run_time_in_the_twin():
    """rustc -O folds 1.8446744e19f32.powi(-2) to 2.9e-39, but computes 0 at run time, as Rattle does (seed 1308)."""
    line = "show(&x.powi(1-3));"
    assert random_src.spell([line], "C") == [line] and random_src.spell([line], "X") == ["show(&x.powi_at_run_time(1-3));"]
