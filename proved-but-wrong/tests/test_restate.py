from pathlib import Path

from pbw import restate

FRUGAL = Path(__file__).resolve().parents[3] / "rattle/rattle/tests/programs/allowing/frugal/proofs/Guarantee.antt"


def test_render_matches_frugal_claim():
    c = restate.Claim("frugal", status=42, limit="all_but {0} (runs_out_of_heap {0})")
    text = restate.render(c)
    orig = FRUGAL.read_text()
    for field in ("always = NoIo;", "ensures = λ status _. status ≡ 42;", "may_panic = true;", "total = none;", "detaches = true;",
                  "limit = some (all_but {0} (runs_out_of_heap {0}));"):
        assert field in text and field in orig, field
    assert "pbw_claim = refl" in text


def test_wrong_status_changes_text():
    assert "status ≡ 41" in restate.render(restate.Claim("frugal", status=41))


def test_only_a_refusal_of_our_own_file_counts_as_a_different_claim():
    assert restate.verdict("", 0) == {"result": "equal"}
    refused = ("error: the two types differ\n --> proofs/PbwGuarantee.antt:21:13\n21 | pbw_claim = refl\n"
               "      but this has type `main-guarantee {𝓁} ≡ main-guarantee {𝓁}`\n")
    assert restate.verdict(refused, 1)["result"] == "differs"
    unread = "error: module `Rattle.frugal.crate.proofs.PbwGuarantee` could not be loaded\n --> proofs/PbwGuarantee.antt:1:1\n"
    assert restate.verdict(unread, 1)["result"] == "error"  # it was once taken for `differs`
    assert restate.verdict("no space left on device", 1)["result"] == "error"


def test_a_total_main_is_stated_as_boxes_does():
    """A main that can't panic makes no reports, so its claim stands without `apart_from_reports`."""
    c = restate.Claim("boxes", status=7, may_panic=False, total="some usual_assumptions", detaches=False)
    claim = lambda s: s[s.index("main-guarantee {𝓁} ≡"):s.index("= refl")].split("\n}")[0]
    assert claim(restate.render(c)) == claim((FRUGAL.parents[3] / "boxes/proofs/Guarantee.antt").read_text())
    assert "use NoIo, usual_assumptions\n" in restate.render(c)


def test_the_module_line_stands_above_the_definitions():
    lib = "-- c\n\nfrom A use T\nmod proofs ⦃t : T⦄ where\nuse B\n\nx = y\n"
    assert restate.declare(lib) == "-- c\n\nfrom A use T\nmod proofs ⦃t : T⦄ where\nmod PbwGuarantee\nuse B\n\nx = y\n"
    assert restate.declare("-- c\npub mod Laws\npub from X use y\n") == "-- c\nmod PbwGuarantee\npub mod Laws\npub from X use y\n"
