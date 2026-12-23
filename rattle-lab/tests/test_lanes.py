import threading
import time

from rattle_lab import lanes


def _sleep(lane, locks, dur=0.4):
    with lanes.hold(lane, locks):
        time.sleep(dur)


def test_heavy_serializes(tmp_path):
    t0 = time.monotonic()
    ts = [threading.Thread(target=_sleep, args=("heavy", tmp_path)) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert time.monotonic() - t0 >= 0.8


def test_medium_tokens(tmp_path):
    from rattle_lab.lanes import MEDIUM_TOKENS
    t0 = time.monotonic()
    ts = [threading.Thread(target=_sleep, args=("medium", tmp_path)) for _ in range(MEDIUM_TOKENS + 1)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    took = time.monotonic() - t0
    assert 0.8 <= took < 1.2


def test_light_parallel(tmp_path):
    t0 = time.monotonic()
    ts = [threading.Thread(target=_sleep, args=("light", tmp_path)) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert time.monotonic() - t0 < 0.8
