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
