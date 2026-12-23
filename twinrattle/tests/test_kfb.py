import re

from twinrattle import kfb


def test_counts_match_bullets():
    lines = kfb.TM.read_text().splitlines()[284:376]
    tm = sum(1 for l in lines if l.startswith("- "))
    its = kfb.items()
    assert sum(i["source"] == "THREAT_MODEL_DETAILS.md" for i in its) == tm
    ref = kfb.REF.read_text().splitlines()
    assert sum(i["kfb_id"].startswith("KFB-R") for i in its) == sum(1 for l in ref[63:93] if l.startswith("- "))
    for i in its:
        src = (kfb.TM if i["source"].startswith("THREAT") else kfb.REF).read_text().splitlines()
        assert src[i["line"] - 1][2:].strip() == i["quote"]


def test_run_item_detects_a_divergence(tmp_path):
    import json

    import pytest

    from twinrattle import build_mir
    if not (build_mir.RATTLE_DIR / "bazel-bin/library/std/std.rts").exists():
        pytest.skip("needs library code artifacts")
    d = tmp_path / "KFB-T01"
    d.mkdir()
    (d / "meta.json").write_text(json.dumps({"kfb_id": "KFB-T01", "expected_detection": "C≠X"}))
    (d / "case.rt").write_text("fn main() -> u8 { 3 }\n")
    (d / "case.twin.rs").write_text("fn main() { std::process::exit(4) }\n")
    m = kfb.run_item(d, tmp_path / "w")
    assert m["status"] == "reproduced" and m["detected_by"] == ["C≠X"]
    (d / "case.twin.rs").write_text("fn main() { std::process::exit(3) }\n")
    assert kfb.run_item(d, tmp_path / "w")["status"] == "not-reproduced"
