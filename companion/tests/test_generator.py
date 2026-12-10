import threading
import time

import numpy as np
import pytest

from voiceover.cache import AudioCache
from voiceover.config import Config
from voiceover.generator import Generator
from voiceover.subs.parse import Cue
from voiceover.tts.engine import Clip

SR = 16000


def wait_until(pred, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pred():
            return True
        time.sleep(0.005)
    return pred()


class FakeEngine:
    name = "fake"

    def __init__(self, fail_on=()):
        self.texts = []
        self.fail_on = set(fail_on)
        self._lock = threading.Lock()

    def synthesize(self, text):
        with self._lock:
            self.texts.append(text)
        if text in self.fail_on:
            raise OSError("boom")
        return Clip(np.zeros(SR // 2, dtype=np.float32), SR)


def make_cues(starts):
    return [Cue(i, s, s + 1.0, f"c{i}") for i, s in enumerate(starts)]


@pytest.fixture
def gens():
    made = []
    yield made
    for g in made:
        g.stop()


def build(gens, tmp_path, cues, engine=None, **cfg):
    engine = engine or FakeEngine()
    g = Generator(cues, "sha", engine, AudioCache(tmp_path), Config(**cfg))
    gens.append(g)
    return g, engine


def test_generates_in_order_from_position(gens, tmp_path):
    cues = make_cues([0, 10, 20, 30, 40])
    g, eng = build(gens, tmp_path, cues)
    g.set_position(15.0)
    g.start()
    assert wait_until(lambda: all(g.get(i) is not None for i in (2, 3, 4)))
    assert eng.texts[:3] == ["c2", "c3", "c4"]
    assert g.get(2).duration <= 0.5 + 1e-6


def test_seek_reprioritizes(gens, tmp_path):
    cues = make_cues([float(i * 10) for i in range(100)])
    g, eng = build(gens, tmp_path, cues, lookahead_s=30.0)
    g.start()
    assert wait_until(lambda: g.get(0) is not None)
    g.set_position(500.0)
    assert wait_until(lambda: g.get(50) is not None)
    assert "c50" in eng.texts
    after = eng.texts[eng.texts.index("c50") :]
    assert all(int(t[1:]) >= 50 for t in after)
    assert g.get(0) is None  # evicted from RAM


def test_uses_cache_without_engine_call(gens, tmp_path):
    cues = make_cues([0, 10])
    AudioCache(tmp_path).put("sha", "fake", 1, Clip(np.zeros(SR // 4, dtype=np.float32), SR))
    g, eng = build(gens, tmp_path, cues)
    g.set_position(0.0)
    g.start()
    assert wait_until(lambda: g.get(0) is not None and g.get(1) is not None)
    assert eng.texts == ["c0"]


def test_respects_lookahead(gens, tmp_path):
    cues = make_cues([0, 10, 50, 200])
    g, eng = build(gens, tmp_path, cues, lookahead_s=60.0)
    g.set_position(0.0)
    g.start()
    assert wait_until(lambda: g.get(2) is not None)
    time.sleep(0.05)
    assert eng.texts == ["c0", "c1", "c2"]
    assert g.get(3) is None


def test_engine_error_skips_cue_not_crash(gens, tmp_path):
    cues = make_cues([0, 10, 20])
    g, eng = build(gens, tmp_path, cues, engine=FakeEngine(fail_on={"c1"}))
    g.set_position(0.0)
    g.start()
    assert wait_until(lambda: g.get(2) is not None)
    assert g.get(0) is not None and g.get(1) is None
    g.set_position(0.0)  # wake again; failed cue must not be retried
    time.sleep(0.05)
    assert eng.texts.count("c1") == 1


class BrokenCache:
    def __init__(self, get_fails=False, put_fails=False):
        self.get_fails = get_fails
        self.put_fails = put_fails

    def get(self, *a):
        if self.get_fails:
            raise OSError("disk read")
        return None

    def put(self, *a):
        if self.put_fails:
            raise OSError("disk full")


@pytest.mark.parametrize("cache", [BrokenCache(put_fails=True), BrokenCache(get_fails=True)])
def test_cache_failure_keeps_synthesized_clip(gens, cache):
    cues = make_cues([0])
    eng = FakeEngine()
    g = Generator(cues, "sha", eng, cache, Config())
    gens.append(g)
    g.start()
    assert wait_until(lambda: g.get(0) is not None)
    assert eng.texts == ["c0"]
