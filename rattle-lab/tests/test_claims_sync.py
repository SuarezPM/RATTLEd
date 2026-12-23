import json

from rattle_lab import claims, cli, finding


def test_lint():
    assert claims.lint_text("This compiler is verified.")
    assert not claims.lint_text("This compiler is PROVED to be verified.")
    assert not claims.lint_text("The target has `proved = False`.")


def test_verify_detects_num(tmp_path):
    (tmp_path / "paper").mkdir()
    (tmp_path / "paper" / "claims.jsonl").write_text("")
    (tmp_path / "paper" / "main.tex").write_text(r"We found \num{42} bugs. \input{../figures/n.tex}")
    probs = claims.verify(tmp_path)
    assert any("num" in p for p in probs) and any("missing" in p for p in probs)


def test_sync_mock(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(finding, "DATA", tmp_path)
    f = finding.new("PB", "x", "PB-K01", "S3", [], root=tmp_path)
    f["state"] = "filed"
    f["dedupe"] = {k: "no-match" for k in ("threat_model", "reference_readme", "antt_soundness", "issues_query", "issues_result")}
    f["reproducer"] = {"path": "x.rt", "lines": 3, "sha256": "b" * 64}
    f["tiers"] = ["TESTED"]
    f["approval"] = {"by": "owner", "at": "2026-12-20T00:00:00Z"}
    f["targets"] = [{"repo": "anthropics/rattle", "kind": "issue", "url": "https://github.com/anthropics/rattle/issues/1"}]
    finding.save(f, tmp_path)
    mock = tmp_path / "mock.json"
    mock.write_text(json.dumps({"https://github.com/anthropics/rattle/issues/1": {"state": "OPEN", "comments": [{"body": "ok"}]}}))
    assert cli.main(["finding", "sync", "--dry-run", "--mock", str(mock)]) == 0
    assert "filed -> acknowledged (dry-run)" in capsys.readouterr().out
