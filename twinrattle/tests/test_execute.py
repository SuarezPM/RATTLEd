"""TR-T010: execution and outcome capture on fake binaries (exit codes, signals, timeouts), sandboxed."""
import os
import stat

from twinrattle import execute


def fake(tmp_path, name, body):
    p = tmp_path / name
    p.write_text("#!/bin/sh\n" + body + "\n")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


def test_exit_status(tmp_path):
    o = execute.run_binary(fake(tmp_path, "ok", "read x; echo got $x; exit 3"), b"7\n", timeout=10)
    assert o["status"] == 3 and o["stdout_excerpt"] == "got 7\n" and not o["timeout"] and o["signal"] is None


def test_signal(tmp_path):
    o = execute.run_binary(fake(tmp_path, "sig", "kill -SEGV $$"), b"", timeout=10)
    assert o["signal"] == 11 and o["status"] is None


def test_timeout(tmp_path):
    o = execute.run_binary(fake(tmp_path, "slow", "sleep 30"), b"", timeout=1)
    assert o["timeout"] and o["status"] is None


def test_no_network_in_sandbox(tmp_path):
    o = execute.run_binary(fake(tmp_path, "net", "curl -sS --max-time 2 https://example.com >/dev/null 2>&1 && exit 9 || exit 0"), b"", timeout=10)
    assert o["status"] == 0


def test_interpreter_kinds():
    assert execute.classify_interpreter(1, b"", b"undefined behavior: read of uninitialized memory") == "ub"
    assert execute.classify_interpreter(0, b"ok", b"") is None


def test_high_exit_status_is_not_a_signal(tmp_path):
    """A Rattle `main` returns a u8: 142 is an exit status, not signal 14 (reference operators/casts.rt)."""
    for sandboxed in (True, False):
        o = execute.run_binary(fake(tmp_path, "hi", "exit 142"), b"", timeout=10, sandboxed=sandboxed)
        assert o["status"] == 142 and o["signal"] is None, (sandboxed, o)


def test_without_a_sandbox_of_its_own_a_program_finds_an_empty_folder(tmp_path, monkeypatch):
    from twinrattle import execute
    monkeypatch.setattr(execute, "IN_DOCKER", True)
    p = tmp_path / "p.sh"
    p.write_text("#!/bin/sh\nls\ntouch left-over\n")
    p.chmod(0o755)
    assert [execute.run_binary(p, b"")["stdout_excerpt"] for _ in range(2)] == ["", ""]
