from rattle_lab import dedupe, draft


def test_dedupe_finds_threat_model_line():
    d = dedupe.dedupe(["derived", "partial_cmp"], run_gh=False)
    assert d["threat_model"].startswith("match:rattle/rattle/docs/THREAT_MODEL_DETAILS.md:")
    line = int(d["threat_model"].split(";")[0].rsplit(":", 1)[1])
    assert 250 <= line <= 330
    assert d["issues_result"] == "skipped"


def test_draft_golden():
    f = {"finding_id": "TR-F-0001", "project": "TR", "title": "T", "class": "TR-D1", "severity": "S2", "tiers": ["TESTED"],
         "run_ids": ["R1", "R2"], "commands": ["rattle build x"], "oracle": "rustc", "expected": "E", "observed": "O",
         "dedupe": {"threat_model": "no-match", "reference_readme": "no-match", "antt_soundness": "no-match", "issues_query": "q", "issues_result": "none"}}
    text = draft.render(f)
    for part in ("### Summary\nT", "PROVED-claim affected: no", "rattle build x", "**Expected** (per rustc): E", "`q` → none", "RunRecords R1, R2"):
        assert part in text
