import json

from twinrattle import build_r, execute, kfb


def _item(root, name, src, c):
    d = root / name
    d.mkdir(parents=True)
    (d / "case.rs").write_text(src)
    (d / "meta.json").write_text(json.dumps({"kfb_id": name, "expected_detection": "R≠C", "detected_by": [], "status": "not-reproduced", "outcomes": {"C": c}}))
    return d


def test_reference_run_fills_r_and_the_status(tmp_path, monkeypatch):
    a = _item(tmp_path / "items", "KFB-R91", "fn main() -> u8 { 1 }", {"status": 1})
    b = _item(tmp_path / "items", "KFB-R92", "fn main() -> u8 { 1 }", {"status": 1})
    monkeypatch.setattr(build_r, "build", lambda *a, **k: {"rc": 0, "stderr": "", "skipped_cases": []})
    monkeypatch.setattr(execute, "run_binary", lambda p, stdin, **k: {"status": 1 + stdin[0], "signal": None, "stdout_excerpt": ""})
    kfb.run_reference([a, b], tmp_path / "w")
    ma, mb = (json.loads((d / "meta.json").read_text()) for d in (a, b))
    assert (ma["status"], ma["outcomes"]["R"]["status"]) == ("not-reproduced", 1)
    assert (mb["status"], mb["detected_by"], mb["outcomes"]["R"]["status"]) == ("reproduced", ["R≠C"], 2)
    # `main` must be visible to the dispatcher: batch.rewrite only sees it at the start of a line.
    assert "pub fn main" in (tmp_path / "w/cases/case0.rt").read_text()
    # the header must not move the lines of the case (KFB-R14 prints one)
    assert (tmp_path / "w/src/p0.rt").read_text() == "#![dialect(Rust)] pub fn main() -> u8 { 1 }"


def test_a_panic_is_the_same_outcome_in_both_compilers():
    assert kfb.key({"signal": 4, "stdout_sha256": "x"}) == kfb.key({"status": 101, "stdout_sha256": "x"})


def test_an_item_about_the_reference_stays_todo_until_a_batch_builds(tmp_path, monkeypatch):
    d = _item(tmp_path / "items", "KFB-R93", "fn main() -> u8 { 1 }\n", {"status": 1})
    assert kfb.run_item(d, tmp_path / "w0")["status"] == "todo"
    monkeypatch.setattr(build_r, "build", lambda *a, **k: {"rc": 1, "stderr": "invalid", "skipped_cases": []})
    assert kfb.run_reference([d], tmp_path / "w")[0]["status"] == "todo"


def test_a_refusal_that_stage0_pins_on_an_item_counts_even_if_the_batch_fails(tmp_path, monkeypatch):
    a = _item(tmp_path / "items", "KFB-R94", "fn main() -> u8 { 1 }\n", {"status": 1})
    b = _item(tmp_path / "items", "KFB-R95", "fn main() -> u8 { 1 }\n", {"status": 1})
    for d in (a, b):
        kfb.run_item(d, tmp_path / "w0")
    (a / "meta.json").write_text(json.dumps({**json.loads((a / "meta.json").read_text()), "expected_refusal": "no such method"}))
    skipped = ["skipped 7 cases::case0::main: no such method"]
    monkeypatch.setattr(build_r, "build", lambda *a, **k: {"rc": 1, "stderr": "no MIR for 7", "skipped_cases": skipped})
    ma, mb = kfb.run_reference([a, b], tmp_path / "w")
    assert (ma["status"], ma["detected_by"]) == ("reproduced", ["R≠C"])
    assert ma["outcomes"]["R"]["refused"] == "cases::case0::main: no such method"
    assert mb["status"] == "todo"  # nothing in the batch's failure is about this one


def test_an_item_alone_shows_whether_stage0_can_read_its_names(tmp_path, monkeypatch):
    """A form that stage0 can't name refuses the whole crate, so such an item needs a run of its own."""
    t = tmp_path / "template"
    (t / "src").mkdir(parents=True)
    for f in ("Crate_core", "Part1_cases.out", "Syntax100_cases", "src/StepPart1_cases.antt", "src/Crate_core.antt"):
        (t / f).write_text("x")
    (t / "src/Lib.antt").write_text("pub mod Crate_core\npub mod StepPart1_cases\n")
    fake = tmp_path / "stage0.sh"
    fake.write_text('cd "$WORK"; [ ! -e Syntax100_cases ] && [ ! -e src/StepPart1_cases.antt ] && ! grep -q cases src/Lib.antt && [ -e Crate_core ] || exit 9\n'
                    'echo "names: cases" >&2\nif grep -q trait ../cases/case0.rt; then echo \'record {failures = X.Failures.undecided "a named impl" ∷ []\' >&2; exit 255; fi\n'
                    'touch Crate_cases; sleep 60\n')
    monkeypatch.setattr(build_r, "STAGE0", fake)
    a = _item(tmp_path / "items", "KFB-N91", "trait T {}\nfn main() -> u8 { 1 }\n", {"status": 1})
    b = _item(tmp_path / "items", "KFB-N92", "fn main() -> u8 { 1 }\n", {"status": 1})
    assert kfb.names_refusal(a, t, tmp_path / "wa") == 'undecided "a named impl"'
    assert kfb.names_refusal(b, t, tmp_path / "wb") is None
    m = json.loads((a / "meta.json").read_text())
    assert (m["status"], m["detected_by"], m["outcomes"]["R"]) == ("reproduced", ["R≠C"], {"refused": 'names: undecided "a named impl"'})
    assert json.loads((b / "meta.json").read_text())["status"] == "not-reproduced"


def test_two_stage0_runs_never_start_at_once(tmp_path, monkeypatch):
    """Each one writes rattle/build/mounts anew when it starts, and removes the other's half-written folder."""
    import threading
    import time

    monkeypatch.setattr(build_r, "START_LOCK", tmp_path / "lock")
    log = []

    def run(k):
        w = tmp_path / str(k)
        w.mkdir()
        with build_r.starting(w):
            log.append(("start", k))
            time.sleep(0.3)
            log.append(("mounted", k))
            (w / "proof.log").write_text("")
            time.sleep(0.5)

    ts = [threading.Thread(target=run, args=(k,)) for k in range(2)]
    t0 = time.monotonic()
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert [a for a, _ in log] == ["start", "mounted"] * 2 and time.monotonic() - t0 < 1.5


def test_a_refusal_counts_only_for_the_documented_reason(tmp_path, monkeypatch):
    """KFB-R20 (a thread local) once counted as reproduced because stage0 lacks a method that its case calls."""
    a, b, c, d = (_item(tmp_path / "items", f"KFB-R8{k}", "fn main() -> u8 { 1 }\n", {"status": 1}) for k in range(4))
    for x in (a, b, c, d):
        kfb.run_item(x, tmp_path / "w0")
    for x in (a, c):
        m = json.loads((x / "meta.json").read_text())
        (x / "meta.json").write_text(json.dumps({**m, "expected_refusal": "bound"}))
    skipped = ["skipped 7 cases::case0::main: a bound doesn't hold", "skipped 8 cases::case1::main: no such method",
               "skipped 9 cases::case2::_::clone: a bound doesn't hold"]  # in the last, `main` needs the function that is left out
    monkeypatch.setattr(build_r, "build", lambda *a, **k: {"rc": 1, "stderr": "no MIR", "skipped_cases": skipped})
    ms = kfb.run_reference([a, b, c, d], tmp_path / "w")
    assert [m["status"] for m in ms] == ["reproduced", "not-reproduced", "reproduced", "todo"]
    assert ms[1]["outcomes"]["R"]["refused"] == "cases::case1::main: no such method" and ms[1]["detected_by"] == []
