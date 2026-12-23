"""The recorded lint results on the calibration set are what the lint says now (they once weren't: a control had changed)."""
import json

from pbw import calib


def test_recorded_lint_is_current(tmp_path, monkeypatch):
    monkeypatch.setattr(calib, "BUILD", tmp_path / "build")
    calib.build()
    assert json.loads(json.dumps(calib.run_lint())) == json.loads((calib.REPO / "data" / "calibration.lint.v1.json").read_text())
