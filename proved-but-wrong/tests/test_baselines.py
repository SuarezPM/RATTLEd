"""PB-T026 mapping helpers (pure)."""
from pbw import baselines


def test_changed_lines():
    p = "--- a/src/lib.rt\n+++ b/src/lib.rt\n@@ -24,6 +24,8 @@\n #[total]\n pub fn max(x: u8, y: u8) -> u8\n     ensures { r }\n+    requires { x < 3 }\n+    requires { x > 5 }\n {\n"
    assert baselines.changed_lines(p) == {"src/lib.rt": {27, 28}}


def test_findings_walks_nested_json():
    doc = {"results": [{"file": "a/src/lib.rt", "findings": [{"line": 27, "severity": "warning", "rule": "RCL001"}]}]}
    assert baselines.findings(doc) == [{"file": "a/src/lib.rt", "line": 27, "severity": "warning", "rule": "RCL001"}]
