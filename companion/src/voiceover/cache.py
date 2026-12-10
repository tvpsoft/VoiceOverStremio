"""On-disk FLAC cache of synthesized clips: root/<sub_sha>/<engine>/<cue_index>.flac."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from voiceover.tts.engine import Clip


def _safe(name: str) -> str:
    return re.sub(r"[^\w-]", "_", name)  # unicode letters/digits, "_" and "-" kept


class AudioCache:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def _path(self, sub_sha: str, engine: str, cue_index: int) -> Path:
        return self.root / _safe(sub_sha) / _safe(engine) / f"{cue_index}.flac"

    def get(self, sub_sha: str, engine: str, cue_index: int) -> Clip | None:
        path = self._path(sub_sha, engine, cue_index)
        try:
            data, sr = sf.read(path, dtype="float32", always_2d=False)
        except Exception:  # missing or corrupt
            return None
        if data.ndim != 1:
            data = data.mean(axis=1)
        return Clip(np.ascontiguousarray(data, dtype=np.float32), int(sr))

    def put(self, sub_sha: str, engine: str, cue_index: int, clip: Clip) -> None:
        path = self._path(sub_sha, engine, cue_index)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp.flac")
        os.close(fd)
        try:
            sf.write(tmp, clip.samples, clip.sample_rate, format="FLAC")
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
