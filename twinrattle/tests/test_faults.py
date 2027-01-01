import importlib.util
import json
from collections import Counter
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
    ("C-refuses", {"refused": "not supported yet"}, f.ending(0, b""), ("C-refuses", "refused")),  # with another error than in the first release
])
def test_judge(expected, c, x, want):
    assert f.judge(expected, c, x, "no") == want


@pytest.mark.parametrize("compiler, shows", [("first", 43), ("foundation", 28), ("guizo", 28)])
def test_the_saved_answers_are_those_of_judge(compiler, shows):
    saved = json.loads((f.ITEMS.parents[1] / "data" / "forks" / f"2026-12-25.{compiler}.json").read_text(encoding="utf-8"))
    for r in saved["items"]:
        meta = json.loads((f.ITEMS / r["id"] / "meta.json").read_text(encoding="utf-8"))
        assert (r["found"], r["answer"]) == f.judge(r["expected"], r["compiler"], r["rustc"], f.first_error(meta)), r["id"]
    assert saved["count"] == Counter(r["answer"] for r in saved["items"]) and saved["count"]["shows"] == shows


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


STAND_IN = """#!/bin/sh
for word; do
    case "$before" in --output|-o) out=$word;; esac
    case "$word" in *empty.rs*) empty=yes;; esac
    before=$word
done
if [ "$empty" = yes ] && [ "$MODE" != nothing ]; then MODE=0; fi
case "$MODE" in
    [0-9]*) printf '#!/bin/sh\\nexit %s\\n' "$MODE" > "$out"; chmod +x "$out";;
    hangs) exec sleep 30;;
    crashes) echo 'error: half a message' >&2; kill -s SEGV $$;;
    silent) exit 1;;
    bug) echo 'error: compiler bug: lost' >&2; exit 1;;
    *) echo 'error: no' >&2; exit 1;;
esac
"""


@pytest.fixture
def stand_in(tmp_path, monkeypatch):
    """Both compilers are a script that does what its mode says, but builds an empty program."""
    for name in ("rattle", "rustc"):
        (tmp_path / name).write_text(STAND_IN)
        (tmp_path / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setattr(f, "BUILD", 2)

    def run(mode, who="rattle"):
        monkeypatch.setenv("MODE", mode)
        lib = {c: tmp_path / c for c in f.CRATES}
        src = tmp_path / "case.rs"
        src.touch()
        f.check(tmp_path / "rattle", lib)
        return f.with_rattle(tmp_path / "rattle", lib, src, None, None, tmp_path) if who == "rattle" else f.with_rustc(src, None, None, tmp_path)
    return run


@pytest.mark.parametrize("who", ["rattle", "rustc"])
def test_a_breakdown_is_no_refusal(stand_in, who):
    assert stand_in("3", who)["ends"] == "status 3"
    assert stand_in("refuses", who) == {"refused": "error: no"}
    for mode in ("hangs", "crashes", "silent", "bug"):
        with pytest.raises(f.NoAnswer, match="gave no answer"):
            stand_in(mode, who)
    with pytest.raises(f.NoAnswer, match="empty program"):
        stand_in("nothing", who)


def test_a_program_without_a_twin_is_an_error():
    with pytest.raises(ValueError):
        f.twin("fn main() {}")
