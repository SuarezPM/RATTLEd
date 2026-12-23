import pytest

from rattle_lab import finding


def test_lifecycle_guards(tmp_path):
    (tmp_path / "drafts").mkdir()
    f = finding.new("PB", "demo", "PB-K01", "S3", ["01MA8WMBH122QASCHH226DY5VT", "01MA8WMBH122QASCHH226DY5VV"], root=tmp_path)
    fid = f["finding_id"]
    assert fid == "PB-F-0001"
    with pytest.raises(finding.GuardError):
        finding.transition(fid, "deduped", root=tmp_path, ledger_dir=False)   # illegal skip
    finding.transition(fid, "reproduced", root=tmp_path, ledger_dir=False)
    with pytest.raises(finding.GuardError):
        finding.transition(fid, "minimized", root=tmp_path, ledger_dir=False)  # no reproducer
    f = finding.load(fid, tmp_path)
    f["reproducer"] = {"path": "x.rt", "lines": 12, "sha256": "b" * 64}
    finding.save(f, tmp_path)
    finding.transition(fid, "minimized", root=tmp_path, ledger_dir=False)
    with pytest.raises(finding.GuardError):
        finding.transition(fid, "deduped", root=tmp_path, ledger_dir=False)
    f = finding.load(fid, tmp_path)
    f["dedupe"] = {k: "no-match" for k in ("threat_model", "reference_readme", "antt_soundness", "issues_query", "issues_result")}
    finding.save(f, tmp_path)
    finding.transition(fid, "deduped", root=tmp_path, ledger_dir=False)
    finding.transition(fid, "new", root=tmp_path, ledger_dir=False)
    f = finding.load(fid, tmp_path)
    f["tiers"] = ["PROVED"]
    finding.save(f, tmp_path)
    with pytest.raises(finding.GuardError):
        finding.transition(fid, "drafted", root=tmp_path, ledger_dir=False)    # no draft file
    (tmp_path / "drafts" / f"{fid}.md").write_text("x")
    finding.transition(fid, "drafted", root=tmp_path, ledger_dir=False)
    with pytest.raises(finding.GuardError):
        finding.transition(fid, "approved", root=tmp_path, ledger_dir=False)   # no human approval
    f = finding.load(fid, tmp_path)
    f["approval"] = {"by": "agent", "at": "2026-12-20T00:00:00Z"}
    finding.save(f, tmp_path)
    with pytest.raises(finding.GuardError):
        finding.transition(fid, "approved", root=tmp_path, ledger_dir=False)   # agent is not a human
    f["approval"] = {"by": "owner", "at": "2026-12-20T00:00:00Z"}
    finding.save(f, tmp_path)
    assert finding.transition(fid, "approved", root=tmp_path, ledger_dir=False)["state"] == "approved"
    assert finding.transition(fid, "invalid", root=tmp_path, ledger_dir=False)["state"] == "invalid"


def test_cli_refusal_exit_3(tmp_path, monkeypatch):
    from rattle_lab import cli
    monkeypatch.setattr(finding, "DATA", tmp_path)
    f = finding.new("TR", "x", "TR-D1", "S2", [], root=tmp_path)
    assert cli.main(["finding", "transition", f["finding_id"], "filed"]) == 3
