import pytest

from twinrattle import community_run as cr

BUILD = '''
rattle_library(
    name = "low",
    deps = ["@rattle//library/std"],
)
rattle_library(
    name = "mid",
    crate_edition = "2021",
    # deps = ["//x:commented"],
    deps = [":low", "@other//:thing"],
)
rattle_test(
    name = "mid_test",
    crate = ":mid",
)
'''


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "a" / "src").mkdir(parents=True)
    (tmp_path / "a" / "BUILD.bazel").write_text(BUILD)
    (tmp_path / "a" / "src" / "lib.rs").write_text("")
    return tmp_path


def test_targets_order_and_roots(repo):
    ts = cr.targets(repo)
    assert cr.order(ts, "//a:mid") == ["//a:low", "//a:mid"]
    assert ts["//a:mid_test"]["crate"] == "//a:mid"
    assert (ts["//a:mid"]["edition"], ts["//a:mid"]["outside"]) == ("2021", ["@other//:thing"])
    assert cr.root_file(ts["//a:mid"]).name == "lib.rs"


def test_a_target_with_an_outside_dependency_is_one_refused_row(repo, tmp_path):
    rows = cr.run_target("ce:x", repo, "//a:mid_test", tmp_path / "w")
    assert len(rows) == 1 and rows[0]["C"]["refusal"] == "needs @other//:thing"


def test_a_test_with_io_clauses_runs_in_the_other_harness(repo, tmp_path, monkeypatch):
    b = cr.Build(repo, tmp_path / "w")
    monkeypatch.setattr(b, "program", lambda n, root, names: (
        {"built": True, "status": 50 if "with_io_tests" in (b.work / root.rsplit("/", 1)[1]).read_text() else 52}, [{"kind": "normal", "status": 0}]))
    assert b.test("ab", [])[0]["status"] == 50
    monkeypatch.setattr(b, "program", lambda *a: ({"built": True, "status": 52}, [{"kind": "normal", "status": 52}]))
    c, i = b.test("ab", [])
    assert not c["built"] and i[0]["kind"] == "limit"  # neither harness has it: nothing ran, so nothing agrees
