"""Background lookahead generator: synthesizes upcoming cues ahead of playback."""

from __future__ import annotations

import logging
import threading

from voiceover.cache import AudioCache
from voiceover.config import Config
from voiceover.subs.parse import Cue
from voiceover.tts.engine import Clip, TTSEngine
from voiceover.tts.fit import fit_to_slot, slot_for

log = logging.getLogger(__name__)

BEHIND_S = 10.0  # keep recently played cues in RAM this long


class Generator:
    def __init__(self, cues: list[Cue], sub_sha: str, engine: TTSEngine, cache: AudioCache, cfg: Config) -> None:
        self._cues = cues
        self._sha = sub_sha
        self._engine = engine
        self._cache = cache
        self._cfg = cfg
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = False
        self._pos = 0.0
        self._ram: dict[int, Clip] = {}  # fitted clips
        self._failed: set[int] = set()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop = False
        self._thread = threading.Thread(target=self._run, name="voiceover-generator", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop = True
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def set_position(self, media_time: float) -> None:
        with self._lock:
            self._pos = media_time
            hi = media_time + self._cfg.lookahead_s
            lo = media_time - BEHIND_S
            for i in [i for i in self._ram if not lo <= self._cues[i].start <= hi]:
                del self._ram[i]
        self._wake.set()

    def get(self, cue_index: int) -> Clip | None:
        with self._lock:
            return self._ram.get(cue_index)

    def _next_target(self) -> int | None:
        with self._lock:
            pos = self._pos
            hi = pos + self._cfg.lookahead_s
            for cue in self._cues:
                if cue.start < pos:
                    continue
                if cue.start > hi:
                    break
                if cue.index not in self._ram and cue.index not in self._failed:
                    return cue.index
        return None

    def _run(self) -> None:
        while not self._stop:
            self._wake.clear()  # clear before scanning so a concurrent set_position is not lost
            try:
                i = self._next_target()
                if i is None:
                    self._wake.wait()
                    continue
                self._produce(i)
            except Exception:  # noqa: BLE001 - the thread must never die
                log.exception("generator loop error")
                self._wake.wait(0.5)

    def _cached(self, i: int) -> Clip | None:
        try:
            return self._cache.get(self._sha, self._engine.name, i)
        except Exception as e:  # noqa: BLE001 - unreadable cache entry: synthesize instead
            log.warning("cache read for cue %d failed: %s", i, e)
            return None

    def _produce(self, i: int) -> None:
        cue = self._cues[i]
        try:
            raw = self._cached(i)
            if raw is None:
                raw = self._engine.synthesize(cue.text)
                try:
                    self._cache.put(self._sha, self._engine.name, i, raw)
                except Exception as e:  # noqa: BLE001 - disk cache is optional; keep the clip
                    log.warning("cache write for cue %d failed: %s", i, e)
            fitted = fit_to_slot(raw, slot_for(self._cues, i), self._cfg.max_speedup)
        except Exception as e:  # noqa: BLE001 - skip this cue, keep going
            log.warning("cue %d failed (%s); skipping", i, e)
            with self._lock:
                self._failed.add(i)
            return
        with self._lock:
            lo = self._pos - BEHIND_S
            hi = self._pos + self._cfg.lookahead_s
            if lo <= cue.start <= hi:  # drop if a seek moved the window meanwhile
                self._ram[i] = fitted
            # else: stays in disk cache only; not marked failed
