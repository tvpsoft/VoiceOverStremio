import os
import shutil

import numpy as np
import pytest

from voiceover.config import Config
from voiceover.subs.parse import Cue
from voiceover.tts import engine as engine_mod
from voiceover.tts.engine import Clip, SayEngine, make_engine
from voiceover.tts.fit import fit_to_slot, slot_for


def tone(seconds: float, sr: int = 16000) -> Clip:
    t = np.arange(int(seconds * sr)) / sr
    return Clip((0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), sr)


def test_fit_no_stretch_when_fits():
    assert fit_to_slot(tone(1.0), 2.0, 1.3).duration == pytest.approx(1.0)


def test_fit_speeds_up():
    assert fit_to_slot(tone(2.4), 2.0, 1.3).duration == pytest.approx(2.0, abs=0.05)


def test_fit_caps_speedup():
    assert fit_to_slot(tone(4.0), 2.0, 1.3).duration == pytest.approx(3.08, abs=0.05)


def test_slot_for_last_cue():
    cues = [Cue(1, 1.0, 2.0, "a"), Cue(2, 4.0, 5.5, "b")]
    assert slot_for(cues, 0) == pytest.approx(3.0)
    assert slot_for(cues, 1) == pytest.approx(3.5)


@pytest.mark.skipif(shutil.which("say") is None, reason="no macOS say")
def test_say_engine_produces_audio():
    clip = SayEngine().synthesize("Xin chào")
    assert clip.samples.dtype == np.float32 and clip.samples.ndim == 1
    assert clip.duration > 0.3


@pytest.mark.skipif(shutil.which("say") is None, reason="no macOS say")
def test_say_engine_dash_prefixed_text():
    assert SayEngine().synthesize("- Xin chào").duration > 0.3


def test_make_engine_falls_back(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no model")

    monkeypatch.setattr(engine_mod, "VieNeuEngine", boom)
    assert isinstance(make_engine(Config()), SayEngine)


@pytest.mark.skipif(os.environ.get("VOICEOVER_SLOW_TESTS") != "1", reason="loads VieNeu (~30 s)")
def test_vieneu_engine_real():
    eng = engine_mod.VieNeuEngine(Config().voice, Config().tts_model)
    assert eng.synthesize("Xin chào").duration > 0.3


class _Overlap:
    def __init__(self):
        import threading

        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()

    def run(self):
        import time

        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        time.sleep(0.05)
        with self._lock:
            self.active -= 1


def _run_two(fn):
    import threading

    threads = [threading.Thread(target=fn) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def test_vieneu_synthesize_calls_never_overlap(monkeypatch):
    import sys
    import types

    ov = _Overlap()

    class FakeVieneu:
        sample_rate = 16000

        def __init__(self, mode):
            pass

        def infer(self, text, voice):
            ov.run()
            return np.zeros(160, dtype=np.float32)

    monkeypatch.setitem(sys.modules, "vieneu", types.SimpleNamespace(Vieneu=FakeVieneu))
    eng = engine_mod.VieNeuEngine("v", "m")
    _run_two(lambda: eng.synthesize("x"))
    assert ov.max_active == 1


def test_say_synthesize_calls_never_overlap(monkeypatch):
    ov = _Overlap()
    monkeypatch.setattr(engine_mod.subprocess, "run", lambda *a, **k: ov.run())
    monkeypatch.setattr(engine_mod.sf, "read", lambda *a, **k: (np.zeros((160, 1), dtype=np.float32), 16000))
    eng = SayEngine()
    _run_two(lambda: eng.synthesize("x"))
    assert ov.max_active == 1


class FakeVieneu:
    def resolve_voice_name(self, name):
        return {"Mai Anh": "Mai Anh", "mai": "Mai Anh"}.get(name)


def test_vieneu_with_voice_shares_model_and_lock():
    import threading
    shared = (FakeVieneu(), threading.Lock())
    eng = engine_mod.VieNeuEngine("Hải Đăng", "v3turbo", _shared=shared)
    other = eng.with_voice("mai")  # alias resolves to the preset name
    assert other.voice == "Mai Anh" and other.name == "vieneu-v3turbo-Mai Anh"
    assert other._tts is eng._tts and other._lock is eng._lock
    assert eng.with_voice("Không Có") is eng
    assert eng.with_voice("Hải Đăng") is eng
