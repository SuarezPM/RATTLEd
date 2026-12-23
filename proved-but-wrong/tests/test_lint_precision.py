"""PB-T046: the sample of lint hits, and how two answers count."""
from collections import Counter

from pbw import lint_precision as lp


def test_the_sample_is_fixed_and_bounded():
    a, b = lp.sample(), lp.sample()
    assert [o["obs_id"] for o in a] == [o["obs_id"] for o in b]
    assert max(Counter(o["result"]["detector"] for o in a).values()) == 20


def test_every_question_has_the_code_and_the_meaning():
    for o in lp.sample():
        q = lp.question(o)
        assert len(q) < 120_000 and lp.meaning(o["result"]["detector"]) in q


def test_a_hit_counts_only_if_both_say_so():
    case = lambda i, f: {"obs_id": i, "target": {"file": f}, "result": {"detector": "D06"}}
    cases = [case("a", "src/x.rt"), case("b", "tests/fixtures/y.rt"), case("c", "src/z.rt")]
    s = lp.summary(cases, {"m": {"a": "misleads", "b": "misleads", "c": "absent"}, "n": {"a": "misleads", "b": "harmless", "c": "harmless"}})
    assert s["all"]["hit"] == 1 and s["all"]["n"] == 3 and s["all"]["either"] == 2 and s["all"]["present"] == 2 and s["all"]["agree"] == 1
    assert s["staged"]["n"] == 1 and s["in the wild"]["hit"] == 1
