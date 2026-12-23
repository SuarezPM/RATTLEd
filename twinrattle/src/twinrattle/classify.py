"""Oracle logic, TR-R3 (TR-FR-004): classification is a pure function of stored observations.

Outcome dicts: {"accepted": bool, "stdout_sha256": str, "status": int|None, "signal": int|None, "timeout": bool}
Interpreter runs additionally may have {"kind": "ub"|"fault"|None}.
"""
from __future__ import annotations


def _same(a: dict | None, b: dict | None) -> bool:
    if a is None or b is None:
        return False
    return (a.get("stdout_sha256"), a.get("status"), a.get("signal"), bool(a.get("timeout"))) == \
           (b.get("stdout_sha256"), b.get("status"), b.get("signal"), bool(b.get("timeout")))


def classify(R: dict | None, C: dict, I: list[dict], X: dict | None = None, skipped: bool = False) -> tuple[str, str | None]:
    """Returns (class, attribution). Attribution is set only for TR-D1..D3 (and D6 notes)."""
    if any(i.get("kind") in ("ub", "fault") for i in I):
        return "ub-tainted", None
    if not C.get("accepted", False):
        if X is not None and X.get("accepted", False):
            return "TR-D5", None
        return "rejected-by-C", None
    if skipped and X is not None and not X.get("accepted", False) and X.get("refusal") and C.get("status") is None and C.get("signal") is None and not C.get("timeout"):
        return "rejected-by-X", None  # rustc gave up on the twin, so the program wasn't run: no verdict
    if skipped:
        # No reference verdict, but C, I and X still compare among themselves.
        if I and I[0].get("kind") != "limit" and not _same(C, I[0]):
            return "TR-D0", None
        if X is not None and X.get("accepted", False) and not _same(X, C):
            return "TR-D6", None
        return "reference-skipped", None
    if R is None or not R.get("accepted", False):
        return "TR-D4", None
    if I and I[0].get("kind") != "limit" and not _same(C, I[0]):
        return "TR-D0", None
    if _same(R, C):
        if X is not None and X.get("accepted", False) and not _same(X, C):
            return "TR-D6", None
        return "agree", None
    if bool(R.get("timeout")) != bool(C.get("timeout")):
        cls = "TR-D3"
    elif R.get("stdout_sha256") != C.get("stdout_sha256"):
        cls = "TR-D1"
    else:
        cls = "TR-D2"
    if X is not None and X.get("accepted", False):
        if _same(X, C):
            return cls, "reference-suspect"
        if _same(X, R):
            return cls, "compiler-suspect"
    return cls, "manual"
