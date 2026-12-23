from twinrattle import community


def _repo(tmp_path, main, lib="pub fn f() -> u8 { 1 }"):
    for d, build, src in (("cli", 'rattle_binary(\n    name = "cli",\n    deps = ["//lib", "@rattle//library/std"],\n)', main),
                          ("lib", 'rattle_library(name = "lib")', lib)):
        (tmp_path / d / "src").mkdir(parents=True)
        (tmp_path / d / "BUILD.bazel").write_text(build)
    (tmp_path / "cli/src/main.rt").write_text(main)
    (tmp_path / "lib/src/lib.rt").write_text(lib)
    return tmp_path


def test_a_plain_program_is_kept(tmp_path):
    r = community.scan_repo(_repo(tmp_path, 'fn main() { println!("{}", lib::f()) }'))
    assert r["targets"] == ["//cli:cli"] and r["excluded"] == {}


def test_a_dependency_with_threads_or_ffi_excludes_the_program(tmp_path):
    r = community.scan_repo(_repo(tmp_path, "fn main() {}", 'extern "C" { fn puts(); }\npub fn f() { std::thread::spawn(|| ()); }'))
    assert r["targets"] == [] and r["excluded"] == {"//cli:cli": ["ffi", "threads"]}


def test_a_comment_does_not_exclude(tmp_path):
    assert community.scan_repo(_repo(tmp_path, "// no thread::spawn here\nfn main() {}"))["targets"] == ["//cli:cli"]
