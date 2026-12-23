import json

from twinrattle import kfb


def test_an_item_may_have_a_dependency(tmp_path):
    d = tmp_path / "KFB-X"
    d.mkdir()
    (d / "meta.json").write_text(json.dumps({"kfb_id": "KFB-X", "expected_detection": "C≠X"}))
    (d / "dep.rs").write_text("pub fn three() -> u8 { 3 }\n")
    (d / "case.rs").write_text("fn main() -> u8 { dep::three() }\n")
    m = kfb.run_item(d, tmp_path / "w")
    assert {k: v["status"] for k, v in m["outcomes"].items()} == {"C": 3, "X": 3}


def test_an_item_may_name_its_edition(tmp_path, monkeypatch):
    import json
    import subprocess
    from twinrattle import kfb
    d = tmp_path / "KFB-T9"
    d.mkdir()
    (d / "meta.json").write_text(json.dumps({"kfb_id": "KFB-T9", "expected_detection": "C≠X", "edition": "2018"}))
    (d / "case.rs").write_text("fn main() -> u8 { 1 }\n")
    seen, real = [], subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda a, **k: seen.append(a) or real(a, **k))
    kfb.run_item(d, tmp_path / "w")
    assert any("kfb/2018" in a for a in seen) and any(a[0] == "rustc" and "2018" in a for a in seen)
