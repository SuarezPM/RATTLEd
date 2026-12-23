"""PB-T018: golden diffs of ⊥-probe insertion on 5 rattle test programs; PB-T021 escalation rule."""
from pathlib import Path

import pytest

from pbw import probe, rtscan

R = Path(__file__).resolve().parents[3] / "rattle/rattle/tests/programs"
GOLD = Path(__file__).parent / "fixtures/probe"
PICKS = [("separate/a/src/lib.rt", "best"), ("allowing/frugal/src/main.rt", "half"),
         ("counter/src/main.rt", "count"), ("quadratic/roots/src/lib.rt", "root")]


@pytest.mark.parametrize("rel,name", PICKS)
def test_golden(rel, name):
    src = (R / rel).read_text()
    it = next(i for i in rtscan.scan_text(src, rel) if i.name == name)
    assert probe.eligible(it)[0]
    got = probe.diff(src, probe.apply(src, probe.plan(src, it)), rel)
    assert got == (GOLD / f"{rel.replace('/', '_')}.{name}.diff").read_text()


def test_io_functions_skipped():
    src = (R / "cat/src/main.rt").read_text()
    it = next(i for i in rtscan.scan_text(src) if i.name == "write_all")
    assert probe.eligible(it) == (False, "io-clauses")


def test_skips():
    src = "fn main() -> u8\n    ensures { result ≡ 1 }\n{ 1 }\nfn plain(x: u8) -> u8 { x }\nasync fn later() -> u8\n    ensures { result ≡ 1 }\n{ 1 }\n"
    reasons = {i.name: probe.eligible(i)[1] for i in rtscan.scan_text(src)}
    assert reasons == {"main": "main", "plain": "no-clauses-or-marks", "later": "async"}


def test_marks_only_inserts_before_body():
    src = "#[total]\nfn f(x: u8) -> u8 {\n    x\n}\n"
    it = rtscan.scan_text(src)[0]
    new = probe.apply(src, probe.plan(src, it))
    assert new == "#[total]\nfn f(x: u8) -> u8\n    ensures pbw_probe { ⊥ }\n{\n    x\n}\n"


def test_escalation(tmp_path):
    obs = {"entry": "ce:x@000000000000", "target": {"file": "a.rt", "item_path": "f"}, "run_ids": ["01MA8YCWM1QWDXZ0D9VTKKK9WW", "01MA8YCWM1QWDXZ0D9VTKKK9WX"],
           "result": {"status": "certified", "total_marked": True}}
    (tmp_path / "tr").mkdir()
    f = probe.escalate(obs, d25_unsat=False, findings_root=tmp_path, tr_inbox=tmp_path / "tr" / "inbox.md")
    assert f["severity"] == "S1" and f["class"] == "PB-K1-escalated" and obs["result"]["escalated"]
    assert "PB-F-0001" in (tmp_path / "tr" / "inbox.md").read_text()
    assert probe.escalate(dict(obs, result={"status": "certified", "total_marked": True}), d25_unsat=True, findings_root=tmp_path) is None
    assert probe.escalate(dict(obs, result={"status": "open", "total_marked": True}), d25_unsat=False, findings_root=tmp_path) is None


def test_goal_name_has_module_prefix(tmp_path):
    from pbw import rtscan
    src = tmp_path / "c" / "src"
    (src / "a").mkdir(parents=True)
    (src / "a" / "b.rt").write_text("fn f(x: u8) -> u8\n    ensures { result ≡ x }\n{\n    x\n}\n")
    (src / "lib.rt").write_text("mod a;\n")
    it = rtscan.scan_text((src / "a" / "b.rt").read_text(), "a/b.rt")[0]
    assert probe.goal_name(tmp_path / "c", src / "a" / "b.rt", it) == "a-b-f"
    it = rtscan.scan_text("fn g() -> u8 { 1 }\n", "lib.rt")[0]
    assert probe.goal_name(tmp_path / "c", src / "lib.rt", it) == "g"


def test_insert_answer_after_a_multiline_import():
    """jattle: the last `from … use` spans several indented lines; the new import must not split it."""
    lib = "from A use x\nfrom B use\n    blanks, blanks-at,\n    other\n\npub f-thing = refl\n"
    out = probe.insert_answer(lib, "g", "c", "omega")
    lines = out.split("\n")
    i = lines.index("from Rattle.c.crate.needs use g-returns-clause-pbw_probe-goal")
    assert lines[i - 1] == "    other" and lines[i - 3] == "from B use"


def test_a_crate_whose_root_is_outside_src(tmp_path):
    """rattle-contract-review keeps its only file beside BUILD.bazel (`root = "scan.rt"`), and was never probed."""
    from pbw import mutloop, probe, rtscan
    (tmp_path / "BUILD.bazel").write_text('rattle_binary(\n    name = "contract_scan",\n    root = "scan.rt",\n    srcs = ["scan.rt"],\n)\n')
    src = "#[total]\nfn span_end(start: u32, len: u32) -> u64\n    ensures { result ≡ start + len }\n{\n    start as u64 + len as u64\n}\n"
    (tmp_path / "scan.rt").write_text(src)
    base, files = probe.sources(tmp_path)
    assert (base, files) == (tmp_path, [tmp_path / "scan.rt"])
    it = rtscan.scan_text(src, "scan.rt")[0]
    assert probe.goal_name(tmp_path, files[0], it) == "span_end"
    assert mutloop.plan(tmp_path, tmp_path, 300, 1)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "lib.rt").write_text(src)
    assert probe.sources(tmp_path) == (tmp_path / "src", [tmp_path / "src" / "lib.rt"])


HEADER = "from RattleGenerated.Prelude use ThisTarget\nmod proofs ⦃this_target : ThisTarget⦄ where\n"


def test_an_answer_gets_the_header_that_its_goal_needs():
    """Without it AnTT refuses the file before any tactic runs, and 832 functions were counted as open on that ground."""
    auto = "pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic\n"
    assert probe.with_target(auto) == HEADER + auto
    assert probe.with_target("-- c\n\n" + auto) == "-- c\n\n" + HEADER + auto
    assert probe.with_target("mod proofs {𝓁} where\n" + auto) == HEADER.replace("proofs ", "proofs {𝓁} ") + auto
    assert probe.with_target(HEADER + auto) == HEADER + auto
    lines = probe.insert_answer(auto, "f", "c", "omega").split("\n")
    assert lines[:2] == HEADER.split("\n")[:2] and lines[2].startswith("from Rattle.c.crate.needs use f-")


def test_open_needs_a_tactic_that_tried(tmp_path):
    from pbw import rtscan
    src = "#[total]\npub fn f(a: u8) -> u8\n    ensures { result ≡ a }\n{\n    a\n}\n"
    (tmp_path / "src").mkdir(), (tmp_path / "proofs").mkdir()
    (tmp_path / "src" / "lib.rt").write_text(src)
    goal = {"name": "returns-clause-pbw_probe", "function": "f"}
    def run(message):
        seen = []
        def dev(only):
            seen.append(only)
            e = [] if len(seen) == 1 else [{"file": "proofs/Lib.antt", "line": 9, "message": message, "missing_fields": [], "function": None, "record": None}]
            return {"passed": False, "errors": e, "open_goals": [goal] if len(seen) == 1 else []}
        return probe.probe_one(dev, tmp_path, tmp_path / "src" / "lib.rt", rtscan.scan_text(src, "src/lib.rt")[0], "c")["status"]
    assert run("`omega`: the goal does not follow from what it read.") == "open"
    assert run("this needs the target, so start the file with these lines") == "error"


def test_libraries_inside_a_project(tmp_path):
    """rattle-crypto's top target names none of its 13 libraries, so none of their contracts had been asked."""
    fn = "#[total]\npub fn f(a: u8) -> u8\n    ensures { result ≡ a }\n{\n    a\n}\n"
    for pkg, rule, extra, code in (("ct", "rattle_library", "", fn), ("old", "rattle_library", ", proved = False", fn), ("plain", "rattle_library", "", "pub fn g() {}\n"), ("top", "rattle_library", "", fn)):
        (tmp_path / pkg / "src").mkdir(parents=True)
        (tmp_path / pkg / "BUILD.bazel").write_text(f'{rule}(name = "x_{pkg}"{extra})\nrattle_test(name = "x_{pkg}_test", crate = ":x_{pkg}")\n')
        (tmp_path / pkg / "src" / "lib.rt").write_text(code)
    assert probe.inner_libraries(tmp_path, "m", {"@m//top:x_top"}) == ["@m//ct:x_ct"]
