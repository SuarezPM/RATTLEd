from pbw import mainclaims

RULE = {"kind": "rattle_binary", "name": "x"}


def _index(main: dict, rule: dict = RULE) -> dict:
    return {"id": "e", "rules": {"//cli": [rule]}, "functions": [{"name": "main", "item_path": "main", "file": "cli/src/main.rt", "marks": [], "clauses": []} | main]}


def test_a_main_with_no_clause_says_nothing_and_a_mark_is_no_contract():
    assert mainclaims.programs(_index({}))[0]["says"] == "nothing"
    assert mainclaims.programs(_index({"marks": ["total"]}))[0]["says"] == "mark"
    assert mainclaims.programs(_index({"clauses": [{"kind": "ensures", "text": "result ≡ 0"}]}))[0]["says"] == "contract"


def test_a_program_that_claims_no_proof_is_left_out():
    assert mainclaims.programs(_index({}, RULE | {"proved": "False"})) == []
