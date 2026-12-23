from twinrattle import figures

RUN = {"built": True}


def test_a_refusal_of_the_reference_is_no_divergence_and_no_verdict():
    rs = [{"source": "gap:macros", "class": "TR-D4", "R": {"built": False}, "I": [{"kind": "normal"}], "X": RUN},
          {"source": "random-topic:numbers", "class": "TR-D6", "I": [{"kind": "limit"}], "X": RUN},
          {"source": "gap:linear", "class": "agree", "R": RUN, "I": [{"kind": "normal"}], "X": RUN},
          {"source": "gap:float", "class": "reference-skipped", "R": RUN, "I": [{"kind": "abort"}], "X": RUN}]
    body, n = figures.campaigns(rs, {"gap:macros": 1.0})
    assert body[-1] == ["all", 4, 1, 3, 4, 1, "1.0"] and n["CampaignSources"] == 4


def test_targets_without_ghost_code_do_not_count():
    rs = [{"entry": "official", "ghost_files": 1, "result": "same-code"}, {"entry": "a", "ghost_files": 0, "result": "same-code"}, {"entry": "a", "ghost_files": 2, "result": "same-run"}]
    body, n = figures.ghost(rs)
    assert body[-1] == ["all", 1, 1] and n["GhostTargets"] == 2 and n["GhostSame"] == 1


def test_a_library_that_differs_only_in_fields_of_eight_bytes_has_the_same_code():
    lib = lambda runs: {"entry": "a", "ghost_files": 1, "result": "other-code", "runs": {"a": runs}}
    n = figures.ghost([lib([8, 8]), lib([8, 9]), lib([-1])])[1]
    assert (n["GhostFingerprint"], n["GhostOther"]) == (1, 2)
