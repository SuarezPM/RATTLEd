import pytest

from twinrattle import reduce


def test_ddmin_finds_what_the_failure_needs():
    calls = []
    need = {3, 17, 40}
    first = lambda cs: next((k for k, xs in enumerate(cs) if calls.append(1) or need <= set(xs)), None)
    assert reduce.ddmin(list(range(64)), first) == [3, 17, 40]
    assert len(calls) < 400


@pytest.mark.parametrize("jobs", [1, 4])
def test_lines_and_then_tokens(jobs):
    src = "fn a() {}\nlet x = f(1, g(2)) + 3;\n\nfn b() {}\n"
    assert reduce.minimize(src, lambda s, _: "g(" in s and reduce.balanced(s), jobs) == "(g())"


def test_tokens_give_back_the_text():
    src = 'let s = "a \\" b"; // c\nlet c = \'\\n\'; x != 1u8\n'
    assert "".join(reduce.TOKEN.findall(src)) == src


def test_a_program_with_no_divergence_is_refused():
    with pytest.raises(ValueError):
        reduce.minimize("x", lambda s, _: False)


def test_brackets_in_texts_and_comments_dont_count():
    assert reduce.balanced('f("(", \'{\'); // [\n') and not reduce.balanced("f(") and not reduce.balanced("(]") and not reduce.balanced("}{")


def test_blocks_keep_a_function_whole():
    src = "struct A;\nfn f() {\n    g(\n1);\n}\n\nfn g() {}\n"
    assert reduce.blocks(src) == ["struct A;\n", "fn f() {\n    g(\n1);\n}\n", "\n", "fn g() {}\n"] and reduce.blocks("f(\n") == ["f(\n"]
