import importlib.util
from pathlib import Path

import pytest

from twinrattle import kfb

spec = importlib.util.spec_from_file_location("faults", Path(__file__).parents[1] / "scripts" / "faults.py")
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


@pytest.mark.parametrize("expected, c, x, want", [
    ("C≠X", f.ending(1, b""), f.ending(0, b""), ("C≠X", "shows")),
    ("C≠X", f.ending(0, b"a"), f.ending(0, b"b"), ("C≠X", "shows")),
    ("C≠X", f.ending(-4, b"a"), f.ending(101, b""), (None, "as rustc")),  # both panic
    ("C≠X", {"refused": "no"}, f.ending(0, b""), ("C-refuses", "refused")),
    ("X-refuses", {"refused": "no"}, {"refused": "no"}, (None, "as rustc")),
    ("X-refuses", f.ending(0, b""), f.ending(1, b""), ("C≠X", "otherwise")),
    ("C-refuses", {"refused": "no"}, f.ending(0, b""), ("C-refuses", "shows")),
])
def test_judge(expected, c, x, want):
    assert f.judge(expected, c, x) == want


def test_the_twin_is_the_one_of_the_benchmark():
    n = 0
    for d in f.ITEMS.iterdir():
        for p in d.glob("case.r[ts]"):
            text = p.read_text()
            if "fn main() -> u8" in text:
                n += 1
                assert f.twin(text) == kfb.make_twin(text)
    assert n > 40


def test_library_wants_what_linking_needs(tmp_path):
    for c in f.CRATES:
        (tmp_path / f"{c}.rti").touch()
    with pytest.raises(SystemExit):
        f.library(tmp_path / "rattle", tmp_path)
    for c in f.CRATES:
        (tmp_path / f"{c}.rts").touch()
    assert f.library(tmp_path / "rattle", None)["std"] == tmp_path / "std.rti"


def test_forks_judge():
    from twinrattle import forks
    ok = {"status": 0, "signal": None, "stdout_sha256": "a"}
    assert forks.judge(ok, dict(ok)) == "agree" and forks.judge(ok, {**ok, "stdout_sha256": "b"}) == "differ"
    assert forks.judge({"refused": "no"}, ok) == "refused by Rattle" and forks.judge({"status": None, "signal": 4}, {"status": 101, "signal": None}) == "agree"
