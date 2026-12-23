import pytest


def test_tree_rss_peak_is_recorded(tmp_path, monkeypatch):
    """TR-T011 needs the peak memory of a whole process tree (stage0 runs several AnTT jobs at once)."""
    from rattle_lab import run
    peak = run.TreeRss(interval=0.1)
    import subprocess
    peak.start()
    p = subprocess.run(["python3", "-c", "b = bytearray(200 * 1024 * 1024); import time; time.sleep(0.6)"])
    peak.stop()
    assert p.returncode == 0 and peak.peak_kib > 150 * 1024


def test_metric_file_is_read_after_the_run(tmp_path):
    """G4 needs a hash the run itself measured, not one written on the command line beforehand."""
    from rattle_lab import run
    f = tmp_path / "m.txt"
    f.write_text("frames_sha256=fe66\nframes=70\n\n")
    assert run.measured_metrics(f) == {"frames_sha256": "fe66", "frames": 70}
    assert run.measured_metrics(tmp_path / "absent.txt") == {}


def test_a_record_that_the_ledger_would_refuse_stops_the_run_before_it_starts(tmp_path):
    """A 7-minute verdict lost its record because of the kind `rl.fresh_verdict`, which was checked only at the end."""
    from rattle_lab import cli
    marker = tmp_path / "ran"
    for bad in (["--kind", "rl.fresh_verdict", "--task", "OR-T001"], ["--kind", "rl.ok", "--task", "T1"]):
        with pytest.raises(SystemExit) as e:
            cli.main(["run", "--project", "OR", *bad, "--lane", "light", "--", "touch", str(marker)])
        assert "lab run: " in str(e.value) and not marker.exists()


def _lab(monkeypatch, *argv):
    from rattle_lab import cli, ledger
    recs = []
    monkeypatch.setattr(ledger, "append", recs.append)
    cli.main(["run", "--project", "OR", "--task", "OR-T034", "--kind", "test.oom", "--lane", "light", "--mem-gib", "0.2", "--", *argv])
    return recs[0]["exit_code"]


def test_a_stopped_scope_is_no_oom(monkeypatch):
    """OR-SC-005 counts heavy-lane OOM kills; four campaigns that were stopped on purpose had been recorded as such."""
    stop = "sleep 0.3; systemctl --user stop $(basename $(cut -d: -f3 /proc/self/cgroup)); sleep 20"
    assert _lab(monkeypatch, "bash", "-c", stop) == "signal:15"


@pytest.mark.oom  # the desktop tells the user that memory is low: run it with `pytest -m oom` after a change to run.py
def test_a_scope_over_its_memory_is_an_oom(monkeypatch):
    assert _lab(monkeypatch, "python3", "-c", "b = bytearray(400 * 1024 * 1024); print(len(b))") == "oom"
