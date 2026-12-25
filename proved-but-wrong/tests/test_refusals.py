from pbw import refusals as r

LIB = """from RattleGenerated.Prelude use ThisTarget
mod proofs {𝓁} ⦃this_target : ThisTarget⦄ where
from Rattle.x.crate.needs use f-returns-goal, f-g-returns-goal

pub ruleset default_tactic = (auto)

pub f-returns : f-returns-goal {𝓁}
unfolding thing
f-returns known =
    omega

pub f-g-returns : f-g-returns-goal {𝓁}
f-g-returns known = grind

-- a lemma
pub helper : ℕ → ℕ
helper n = n
"""


def test_strip_takes_only_the_function_own_answers():
    text, gone = r.strip(LIB, "f", {"f", "f-g"})
    assert gone == ["f-returns"]
    assert "f-returns known" not in text and "omega" not in text and "unfolding" not in text
    assert "f-g-returns known = grind" in text and "helper n = n" in text and "default_tactic" in text


def test_answers_adds_one_for_each_goal():
    text = r.answers(r.strip(LIB, "f", {"f", "f-g"})[0], "f", "x", ["returns", "loop-i"], "omega")
    assert "f-returns known = omega" in text and "f-loop-i known = omega" in text and "absurd" not in text


def test_a_forbidden_certificate_counts_only_if_the_sentinel_alone_fails():
    text = r.forbidden_file("f", "x", "returns", "", "", "forbidden call claim = absurd (claim tt)")
    last = next(i for i, l in enumerate(text.split("\n"), 1) if l.startswith(r.SENTINEL + " = "))
    err = lambda line: {"file": "a/proofs/Forbidden.antt", "line": line, "message": "no"}
    assert r.judge("forbidden", text, "f", {"passed": False, "errors": [err(last)]})["accepted"]
    assert not r.judge("forbidden", text, "f", {"passed": False, "errors": [err(last), err(9)]})["accepted"]
    assert not r.judge("forbidden", text, "f", {"passed": False, "errors": []})["accepted"]  # never read to the end


def test_an_agent_cannot_restate_the_claim_or_assume_it():
    for bad in ("axiom x : ⊥", "forbidden : ⊥", "forbidden {𝓁} : ⊥", "sentinel-of-the-harness = x"):
        assert r.BANNED.search(bad)
    assert not r.BANNED.search("forbidden call claim = absurd (claim tt)")


def test_goals_of_the_proof_at_hand_do_not_count():
    for g in ("loop-month-init", "prove", "prove-2", "loop-i-keep", "x-loop-i-measure", "if-loop-i-init", "blocks-init", "blocks-preserved"):
        assert r.NOT_ASKED.search(g), g
    for g in ("returns", "returns-clause-found", "overflow_add-result-2", "months-requires", "improve-requires", "index-xs", "returns-clause-init"):
        assert not r.NOT_ASKED.search(g), g


def test_a_state_that_a_loop_gives_does_not_count():
    source = "'groups: while i < n { } let blocks = 1;"
    assert r.on_a_loop("claim (record { before = record { groups = record { invariant = x } } })", source) == {"groups"}
    assert r.on_a_loop("record { loop-i = record { } }", source) == {"loop-i"}
    assert not r.on_a_loop("record { args = record { blocks = record { now = 1 } }; my-groups = record { } }", source)


def test_a_run_file_states_the_contract_and_the_test_can_fail():
    body = "needed call = omega\nforbidden call claim = grind claim"
    text = r.run_file("f", "x", "7", "(Some 3)", True, "record { }", "", "", body, False, True)
    assert "needed : (call : ThisCall) → f-requires-as-written {𝓁} (record { }) call 7\nneeded call = omega" in text
    assert "forbidden : (call : ThisCall) → f-ensures-as-written {𝓁} (record { }) call 7 (Some 3) → ⊥\nforbidden call claim = grind claim" in text
    assert "from Rattle.x.contracts use" in text and "returns-goal" not in text
    t = r.run_test("", "f(7)", "got == Some(3)")
    assert "assert!(got == Some(3));" in t and "assert!(!(got == Some(3)));" in t
    assert r.ran("ok      refusal_run::the_run\nFAILED  refusal_run::the_run_turned_round: aborted") == {"the_run": True, "turned_round": False}


def test_the_whole_contract_has_the_types_too():
    text = r.run_file("f", "x", "7", "3", False, "record { }", "", "", "forbidden call claim = grind claim", False, False, True)
    assert "from Rattle.x.crate.contracts use f-ensures\n" in text and "→ f-ensures {𝓁} (record { }) call 7 3 → ⊥" in text and "as-written" not in text
