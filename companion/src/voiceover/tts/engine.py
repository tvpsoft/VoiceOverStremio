"""TTS engines: VieNeu (primary) and macOS `say` (fallback when VieNeu cannot load)."""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from typing import Protocol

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


class VieNeuEngine:
    def __init__(self, voice: str, model: str) -> None:
        from vieneu import Vieneu  # heavy import; loading takes ~30 s

        self.voice = voice
        self.name = f"vieneu-{model}-{voice}"
        self._tts = Vieneu(mode=model)
        self._lock = threading.Lock()  # one model: a slow-to-stop old generator must not overlap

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
