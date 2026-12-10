"""TTS engines: VieNeu (primary) and macOS `say` (fallback when VieNeu cannot load)."""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
import soundfile as sf

from voiceover.config import Config

log = logging.getLogger(__name__)


@dataclass
class Clip:
    samples: np.ndarray  # float32 mono, 1-D
    sample_rate: int

    @property
    def duration(self) -> float:
        return len(self.samples) / self.sample_rate


class TTSEngine(Protocol):
    name: str

    def synthesize(self, text: str) -> Clip: ...

    def with_voice(self, voice: str) -> TTSEngine: ...


class VieNeuEngine:
    def __init__(self, voice: str, model: str, *, _shared: tuple[Any, threading.Lock] | None = None) -> None:
        if _shared is None:
            from vieneu import Vieneu  # heavy import; loading takes ~30 s

            _shared = (Vieneu(mode=model), threading.Lock())
        self.voice = voice
        self._model = model
        self.name = f"vieneu-{model}-{voice}"
        # One model and one lock shared by every voice: a slow-to-stop old generator must not overlap.
        self._tts, self._lock = _shared

    def voices(self) -> list[tuple[str, str]]:
        """``[(label, name), ...]`` preset voices of the loaded model."""
        fn = getattr(self._tts, "list_preset_voices", None)
        return [(str(label), str(name)) for label, name in fn()] if fn is not None else []

    def with_voice(self, voice: str) -> VieNeuEngine:
        """Same loaded model, another preset voice. ``self`` if unchanged or unknown."""
        if voice == self.voice:
            return self
        resolve = getattr(self._tts, "resolve_voice_name", None)
        canonical = resolve(voice) if resolve is not None else voice
        if canonical is None:
            log.warning("unknown VieNeu voice %r; keeping %r", voice, self.voice)
            return self
        if canonical == self.voice:
            return self
        return VieNeuEngine(canonical, self._model, _shared=(self._tts, self._lock))

    def synthesize(self, text: str) -> Clip:
        with self._lock:
            audio = self._tts.infer(text, voice=self.voice)
        samples = np.asarray(audio, dtype=np.float32).reshape(-1)
        return Clip(samples, int(self._tts.sample_rate))


class SayEngine:
    def __init__(self, voice: str = "Linh") -> None:
        self.voice = voice
        self.name = f"say-{voice}"
        self._lock = threading.Lock()

    def voices(self) -> list[tuple[str, str]]:
        return []

    def with_voice(self, voice: str) -> SayEngine:
        return self  # fallback engine: VieNeu voice names do not apply to `say`

    def synthesize(self, text: str) -> Clip:
        with self._lock:
            return self._synthesize(text)

    def _synthesize(self, text: str) -> Clip:
        fd, path = tempfile.mkstemp(suffix=".aiff")
        os.close(fd)
        try:
            subprocess.run(
                ["say", "-v", self.voice, "-o", path, "--", text],
                check=True,
                capture_output=True,
                stdin=subprocess.DEVNULL,
                timeout=30,
            )
            data, sr = sf.read(path, dtype="float32", always_2d=True)
        finally:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
        return Clip(np.ascontiguousarray(data.mean(axis=1), dtype=np.float32), int(sr))


def make_engine(cfg: Config) -> TTSEngine:
    try:
        return VieNeuEngine(cfg.voice, cfg.tts_model)
    except Exception as e:  # noqa: BLE001 - any load failure falls back
        log.warning("VieNeu unavailable (%s); falling back to say -v Linh", e)
        return SayEngine()
