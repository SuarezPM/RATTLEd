"""TR-T005: truth table over every class and attribution branch of TR-R3."""
import pytest

from twinrattle.classify import classify

A = {"accepted": True, "stdout_sha256": "a", "status": 0, "signal": None, "timeout": False}
B = dict(A, stdout_sha256="b")
S = dict(A, status=1)
T = dict(A, timeout=True, stdout_sha256=None, status=None)
NO = {"accepted": False}


@pytest.mark.parametrize("R,C,I,X,skipped,want", [
    (A, A, [dict(A, kind="ub")], None, False, ("ub-tainted", None)),
    (A, A, [dict(A, kind="fault")], None, False, ("ub-tainted", None)),
    (A, NO, [], None, False, ("rejected-by-C", None)),
    (A, NO, [], A, False, ("TR-D5", None)),
    (A, A, [A], None, True, ("reference-skipped", None)),
    (None, A, [B], None, True, ("TR-D0", None)),
    (None, A, [{"kind": "limit"}], A, True, ("reference-skipped", None)),  # I gave no verdict: nothing to compare
    (None, A, [{"kind": "limit"}], B, True, ("TR-D6", None)),
    (A, A, [{"kind": "limit"}], A, False, ("agree", None)),
    (None, A, [A], B, True, ("TR-D6", None)),
    (None, A, [A], A, True, ("reference-skipped", None)),
    (None, A, [A], None, False, ("TR-D4", None)),
    (NO, A, [A], None, False, ("TR-D4", None)),
    (A, A, [B], None, False, ("TR-D0", None)),
    (A, A, [A], None, False, ("agree", None)),
    (A, A, [A], A, False, ("agree", None)),
    (A, A, [A], B, False, ("TR-D6", None)),
    (T, A, [A], None, False, ("TR-D3", "manual")),
    (B, A, [A], None, False, ("TR-D1", "manual")),
    (S, A, [A], None, False, ("TR-D2", "manual")),
    (B, A, [A], A, False, ("TR-D1", "reference-suspect")),
    (B, A, [A], B, False, ("TR-D1", "compiler-suspect")),
    (S, A, [A], dict(A, stdout_sha256="z"), False, ("TR-D2", "manual")),
    (S, A, [A], NO, False, ("TR-D2", "manual")),
])
def test_truth_table(R, C, I, X, skipped, want):
    assert classify(R, C, I, X, skipped) == want


def test_sigtrap_means_reference_unsupported():
    # bootstrap/BACKEND.md "What it leaves out": unlisted float/vector ops and some overflows end in a silent SIGTRAP.
    from twinrattle.campaign import r_unsupported
    assert r_unsupported({"status": None, "signal": 5})
    assert not r_unsupported({"status": 0, "signal": None})
    assert not r_unsupported({"status": None, "signal": 11})
    assert not r_unsupported(None)
