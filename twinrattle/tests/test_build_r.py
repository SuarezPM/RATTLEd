import pytest

from twinrattle import batch, build_r, campaign


def test_a_seeded_work_has_the_library_and_nothing_of_the_cases(tmp_path):
    t = tmp_path / "t"
    (t / "src").mkdir(parents=True)
    for f in ("Crate_std", "Syntax100_std", "Crate_cases", "Syntax100_cases.list", "Part1_cases.out", "Mir0", "Every", "Ends", "Main", "skipped", "stubs", "proof.log",
              "src/Crate_std.antt", "src/StepPart1_cases.antt", "src/Mir0.antt", "src/Seen_std.antt", "src/Whole.antt"):
        (t / f).write_text("x")
    (t / "src/Lib.antt").write_text("pub mod Crate_std\npub mod StepPart1_cases\npub mod Mir0\npub mod Every\npub mod Whole\n")
    build_r.seed(t, tmp_path / "w")
    assert sorted(str(p.relative_to(tmp_path / "w")) for p in (tmp_path / "w").rglob("*") if p.is_file()) == ["Crate_std", "Syntax100_std", "src/Crate_std.antt", "src/Lib.antt"]
    assert (tmp_path / "w/src/Lib.antt").read_text() == "pub mod Crate_std\n"


@pytest.mark.parametrize("err,ours", [("rm: cannot remove 'build/x86-model.new': Directory not empty", False),
                                      ("names: cases\nrecord {failures = X.Failures.undecided \"a\" ∷ []", True), ("error: the program needs, and has no MIR of: f", True)])
def test_only_stage0s_own_verdicts_become_rows(tmp_path, monkeypatch, err, ours):
    """255 rows once said that R refuses, when two runs had only deleted each other's files."""
    (tmp_path / "prog.rs").write_text("fn main() -> u8 { 1 }\n")
    monkeypatch.setattr(build_r, "build", lambda *a, **k: {"rc": 1, "stderr": err, "skipped_cases": []})
    rows = [{"dir": str(tmp_path)}]
    if ours:
        campaign.r_batch(rows, tmp_path)
        assert rows[0]["R"]["refusal"].startswith("stage0: ")
    else:
        with pytest.raises(RuntimeError, match="cannot remove"):
            campaign.r_batch(rows, tmp_path)
