"""Voice audio output: one mono float32 stream, device-latency aware."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Callable

import numpy as np

from voiceover.config import Config, save_device_offset
from voiceover.tts.engine import Clip
from voiceover.tts.fit import stretch

log = logging.getLogger(__name__)

StreamFactory = Callable[[int, Callable[..., None]], Any]
DeviceQuery = Callable[[], "tuple[str, float]"]


def _default_stream_factory(samplerate: int, callback: Callable[..., None]) -> Any:
    import sounddevice as sd

    return sd.OutputStream(samplerate=samplerate, channels=1, dtype="float32", callback=callback)


def _default_device_query() -> tuple[str, float]:
    import sounddevice as sd

    info = sd.query_devices(kind="output")
    return str(info["name"]), float(info["default_samplerate"])


def _resample(samples: np.ndarray, src: int, dst: int) -> np.ndarray:
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    if src == dst or len(samples) == 0:
        return samples
    n = max(1, int(round(len(samples) * dst / src)))
    x = np.linspace(0, len(samples) - 1, n)
    return np.interp(x, np.arange(len(samples)), samples).astype(np.float32)


class VoiceOutput:
    def __init__(
        self,
        cfg: Config,
        *,
        config_path: Path | None = None,
        stream_factory: StreamFactory | None = None,
        device_query: DeviceQuery | None = None,
        monitor_interval: float = 2.0,
    ) -> None:
        self._cfg = cfg
        self._config_path = config_path
        self._factory = stream_factory or _default_stream_factory
        self._query = device_query or _default_device_query
        self._lock = threading.Lock()
        self._buf = np.zeros(0, dtype=np.float32)
        self._pos = 0
        self._closed = False
        self._stop = threading.Event()
        self._name = ""
        self._rate = 48000.0
        self._stream: Any = None
        try:
            self._check_device()
        except Exception as e:  # noqa: BLE001 - no device must not crash the companion
            log.warning("no usable output device (%s); will retry", e)
        self._thread: threading.Thread | None = None
        if monitor_interval > 0:
            self._thread = threading.Thread(
                target=self._monitor, args=(monitor_interval,), daemon=True, name="voiceover-device-monitor"
            )
            self._thread.start()

    # -- stream plumbing -------------------------------------------------
    def _open(self, rate: float) -> Any:
        stream = self._factory(int(rate), self._callback)
        stream.start()
        return stream

    def _callback(self, outdata: Any, frames: int, time_info: Any = None, status: Any = None) -> None:
        try:
            with self._lock:
                chunk = self._buf[self._pos : self._pos + frames]
                n = len(chunk)
                outdata[:n, 0] = chunk
                outdata[n:frames] = 0
                self._pos += n
        except Exception:  # noqa: BLE001 - must never raise on PortAudio's thread
            try:
                outdata[:] = 0
            except Exception:  # noqa: BLE001
                pass

    def _monitor(self, interval: float) -> None:
        while not self._stop.wait(interval):
            try:
                self._check_device()
            except Exception as e:  # noqa: BLE001
                log.warning("device check failed: %s", e)

    def _check_device(self) -> None:
        name, rate = self._query()
        if self._closed or (name == self._name and self._stream is not None):
            return
        log.info("output device changed: %s -> %s", self._name or "(none)", name)
        old = self._stream
        self._stream = None
        self._name = ""  # forces a retry on the next poll if opening fails
        with self._lock:
            self._buf = np.zeros(0, dtype=np.float32)
            self._pos = 0
        if old is not None:
            for op in (old.stop, old.close):
                try:
                    op()
                except Exception as e:  # noqa: BLE001
                    log.warning("closing old stream: %s", e)
        stream = self._open(rate)  # raises -> stays closed, next poll retries
        self._rate = float(rate)
        self._stream = stream
        self._name = name

    # -- public API ------------------------------------------------------
    def play(self, clip: Clip, speed: float = 1.0) -> float:
        """Returns real duration (s); 0.0 and nothing played when no stream is open."""
        if self._stream is None:
            return 0.0
        if speed != 1.0:
            clip = stretch(clip, speed)
        samples = _resample(clip.samples, clip.sample_rate, int(self._rate))
        with self._lock:
            self._buf = samples
            self._pos = 0
        return len(samples) / self._rate

    def flush(self) -> None:
        with self._lock:
            self._buf = np.zeros(0, dtype=np.float32)
            self._pos = 0

    def busy_remaining(self) -> float:
        with self._lock:
            return max(0, len(self._buf) - self._pos) / self._rate

    def device_name(self) -> str:
        return self._name

    def _offset_ms(self) -> int:
        return self._cfg.device_offsets_ms.get(self._name, 0)

    def latency_s(self) -> float:
        base = float(self._stream.latency) if self._stream is not None else 0.0
        return base + self._offset_ms() / 1000

    def adjust_offset(self, delta_ms: int) -> int:
        new = self._offset_ms() + int(delta_ms)
        self._cfg.device_offsets_ms[self._name] = new
        save_device_offset(self._config_path, self._name, new)
        return new

    def close(self) -> None:
        self._closed = True
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        if self._stream is not None:
            for op in (self._stream.stop, self._stream.close):
                try:
                    op()
                except Exception as e:  # noqa: BLE001
                    log.warning("closing stream: %s", e)
