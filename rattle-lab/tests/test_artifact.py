"""`lab artifact pack`: the tarball holds the repo at HEAD, the files it lists, and no path of this machine."""
import subprocess
import tarfile
from pathlib import Path

import pytest

from rattle_lab import artifact


def git(repo, *a):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "home" / "root"
    repo = r / "workspaces" / "demo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "smoke.sh").write_text("#!/bin/bash\ntest -f tool/bin\necho smoke\n")
    (repo / "log.json").write_text(f'{{"err": "{r}/workspaces/demo/case.rs:2"}}\n')
    (repo / "artifact.paths").write_text("# the tool\ntool\n")
    (r / "tool" / "real").mkdir(parents=True)
    (r / "tool" / "bin").write_bytes(b"\x00\xffbin")
    (r / "tool" / "real" / "a").write_text("a")
    (r / "tool" / "link").symlink_to("real/a")
    (r / "tool" / "far").symlink_to(r / "tool" / "real" / "a")
    git(repo, "init", "-q"), git(repo, "add", "."), git(repo, "commit", "-qm", "x")
    (repo / "untracked").write_text("no")
    return r


def packed(root, tmp_path):
    out = artifact.pack("OR", root / "workspaces" / "demo", tmp_path / "o.tar.gz", root=root, records=[])
    with tarfile.open(out) as t:
        t.extractall(tmp_path / "x", filter="tar")
    return tmp_path / "x" / "OR-artifact"


def test_layout_and_links(root, tmp_path):
    a = packed(root, tmp_path)
    assert (a / "tool/bin").read_bytes() == b"\x00\xffbin"
    assert (a / "tool/link").is_symlink() and (a / "tool/link").read_text() == "a"
    assert not (a / "tool/far").is_symlink() and (a / "tool/far").read_text() == "a"
    assert not (a / "workspaces/demo/untracked").exists()


def test_folders_of_another_repo(root, tmp_path):
    other = root / "other"
    for f in ("in/a", "out/b"):
        (other / f).parent.mkdir(parents=True)
        (other / f).write_text(f"{Path.home()}/x")
    git(other, "init", "-q"), git(other, "add", "."), git(other, "commit", "-qm", "x")
    repo = root / "workspaces" / "demo"
    (repo / "artifact.paths").write_text("tool\ngit:other in\n")
    git(repo, "commit", "-qam", "z")
    a = packed(root, tmp_path)
    assert (a / "other/in/a").read_text() == "~/x" and not (a / "other/out").exists()


def test_no_path_of_this_machine(root, tmp_path):
    a = packed(root, tmp_path)
    assert (a / "workspaces/demo/log.json").read_text() == '{"err": "/artifact/workspaces/demo/case.rs:2"}\n'
    assert not [p for p in a.rglob("*") if p.is_file() and str(root).encode() in p.read_bytes()]


def test_a_binary_keeps_its_length(root, tmp_path):
    data = b"\x00" + f"{Path.home()}/.cargo".encode() + b"\x00"
    (root / "tool" / "bin").write_bytes(data)
    a = packed(root, tmp_path)
    new = (a / "tool/bin").read_bytes()
    assert len(new) == len(data) and str(Path.home()).encode() not in new and "tool/bin" in (a / "README-ARTIFACT.md").read_text()


def test_a_path_cut_inside_the_name(root, tmp_path):
    (root / "tool" / "real" / "a").write_text(f'{{"err": "{str(Path.home())[:-3]}"}}')
    assert (packed(root, tmp_path) / "tool/real/a").read_text() == '{"err": "~"}'


def test_kick_the_tires_runs_and_notices_a_change(root, tmp_path):
    a = packed(root, tmp_path)
    r = subprocess.run([str(a / "kick-the-tires.sh")], capture_output=True, text=True)
    assert r.returncode == 0 and "smoke" in r.stdout, r.stderr
    (a / "tool/real/a").write_text("b")
    assert subprocess.run([str(a / "kick-the-tires.sh")], capture_output=True).returncode != 0


def test_a_repo_without_a_smoke_script_is_refused(root, tmp_path):
    repo = root / "workspaces" / "demo"
    git(repo, "rm", "-q", "scripts/smoke.sh"), git(repo, "commit", "-qm", "y")
    with pytest.raises(FileNotFoundError):
        packed(root, tmp_path)
