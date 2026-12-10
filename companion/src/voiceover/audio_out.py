"""Voice audio output: one mono float32 stream, device-latency aware."""

from __future__ import annotations

import ctypes
import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np

from voiceover.config import Config, save_device_offset
from voiceover.tts.engine import Clip
from voiceover.tts.fit import stretch

log = logging.getLogger(__name__)

StreamFactory = Callable[[int, Callable[..., None]], Any]
DeviceQuery = Callable[[], "tuple[str, float]"]
NameWatch = Callable[[], "str | None"]


def _default_stream_factory(samplerate: int, callback: Callable[..., None]) -> Any:
    import sounddevice as sd

    return sd.OutputStream(samplerate=samplerate, channels=1, dtype="float32", callback=callback)


def _default_device_query() -> tuple[str, float]:
    import sounddevice as sd

    info = sd.query_devices(kind="output")
    return str(info["name"]), float(info["default_samplerate"])


def _default_reinit() -> None:
    """Make PortAudio re-enumerate devices (it caches the list and default at init)."""
    import sounddevice as sd

    sd._terminate()
    sd._initialize()


# -- macOS default output device name via CoreAudio (ctypes, no extra dependency) --
def _fourcc(s: str) -> int:
    return int.from_bytes(s.encode("ascii"), "big")


class _PropertyAddress(ctypes.Structure):
    _fields_ = [("mSelector", ctypes.c_uint32), ("mScope", ctypes.c_uint32), ("mElement", ctypes.c_uint32)]


_K_SYSTEM_OBJECT = 1
_K_DEFAULT_OUTPUT = _fourcc("dOut")
_K_SCOPE_GLOBAL = _fourcc("glob")
_K_ELEMENT_MAIN = 0
_K_NAME = _fourcc("lnam")
_K_UTF8 = 0x08000100
_libs: tuple[Any, Any] | None = None


def _coreaudio_libs() -> tuple[Any, Any]:
    global _libs
    if _libs is None:
        ca = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        ca.AudioObjectGetPropertyData.argtypes = [
            ctypes.c_uint32, ctypes.POINTER(_PropertyAddress), ctypes.c_uint32, ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p,
        ]
        ca.AudioObjectGetPropertyData.restype = ctypes.c_int32
        cf.CFStringGetLength.argtypes = [ctypes.c_void_p]
        cf.CFStringGetLength.restype = ctypes.c_long
        cf.CFStringGetMaximumSizeForEncoding.argtypes = [ctypes.c_long, ctypes.c_uint32]
        cf.CFStringGetMaximumSizeForEncoding.restype = ctypes.c_long
        cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
        cf.CFStringGetCString.restype = ctypes.c_bool
        cf.CFRelease.argtypes = [ctypes.c_void_p]
        cf.CFRelease.restype = None
        _libs = (ca, cf)
    return _libs


def _coreaudio_default_output_name() -> str | None:
    """Current macOS default output device name, or None if the lookup fails."""
    try:
        ca, cf = _coreaudio_libs()
        addr = _PropertyAddress(_K_DEFAULT_OUTPUT, _K_SCOPE_GLOBAL, _K_ELEMENT_MAIN)
        dev = ctypes.c_uint32(0)
        size = ctypes.c_uint32(ctypes.sizeof(dev))
        if ca.AudioObjectGetPropertyData(_K_SYSTEM_OBJECT, ctypes.byref(addr), 0, None,
                                         ctypes.byref(size), ctypes.byref(dev)) != 0 or dev.value == 0:
            return None
        addr = _PropertyAddress(_K_NAME, _K_SCOPE_GLOBAL, _K_ELEMENT_MAIN)
        ref = ctypes.c_void_p(None)
        size = ctypes.c_uint32(ctypes.sizeof(ref))
        if ca.AudioObjectGetPropertyData(dev.value, ctypes.byref(addr), 0, None,
                                         ctypes.byref(size), ctypes.byref(ref)) != 0 or not ref.value:
            return None
        try:
            n = cf.CFStringGetMaximumSizeForEncoding(cf.CFStringGetLength(ref), _K_UTF8) + 1
            buf = ctypes.create_string_buffer(n)
            if not cf.CFStringGetCString(ref, buf, n, _K_UTF8):
                return None
            return buf.value.decode("utf-8")
        finally:
            cf.CFRelease(ref)
    except Exception as e:  # noqa: BLE001 - fall back to PortAudio's view
        log.debug("CoreAudio default-output lookup failed: %s", e)
        return None


def _resample(samples: np.ndarray, src: int, dst: int) -> np.ndarray:
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    if src == dst or len(samples) == 0:
        return samples
    n = max(1, int(round(len(samples) * dst / src)))
    x = np.linspace(0, len(samples) - 1, n)
    return np.interp(x, np.arange(len(samples)), samples).astype(np.float32)


def _close_stream(stream: Any) -> None:
    for op in (stream.stop, stream.close):
        try:
            op()
        except Exception as e:  # noqa: BLE001
            log.warning("closing stream: %s", e)


class VoiceOutput:
    def __init__(
        self,
        cfg: Config,
        *,
        config_path: Path | None = None,
        stream_factory: StreamFactory | None = None,
        device_query: DeviceQuery | None = None,
        default_output_name: NameWatch | None = None,
        reinit: Callable[[], None] | None = None,
        monitor_interval: float = 2.0,
        monotonic_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._cfg = cfg
        self._config_path = config_path
        self._factory = stream_factory or _default_stream_factory
        self._query = device_query or _default_device_query
        # The CoreAudio watch and PortAudio re-init only pair with the real sounddevice query;
        # an injected query (tests) gets inert defaults so nothing touches real devices.
        real = device_query is None
        self._watch = default_output_name or (_coreaudio_default_output_name if real else (lambda: None))
        self._reinit = reinit or (_default_reinit if real else (lambda: None))
        self._monotonic = monotonic_fn
        self._lock = threading.Lock()
        self._check_lock = threading.Lock()  # serializes _check_device (monitor vs. callers)
        self._buf = np.zeros(0, dtype=np.float32)
        self._pos = 0
        self._play_end = 0.0
        self._closed = False
        self._stop = threading.Event()
        self._name = ""
        self._watched: str | None = None  # CoreAudio name the current stream was opened for
        self._rate = 48000.0
        self._latency = 0.0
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
        try:
            stream.start()
        except Exception:
            _close_stream(stream)
            raise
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
        with self._check_lock:
            watched = self._watch()
            if watched is None:  # CoreAudio lookup failed: PortAudio's (cached) view only
                name, rate = self._query()
                with self._lock:
                    if self._closed or (name == self._name and self._stream is not None):
                        return
                self._detach()
            else:
                with self._lock:
                    if self._closed or (watched == self._watched and self._stream is not None):
                        return
                    reinit = self._watched is not None or self._stream is not None
                self._detach()
                if reinit:  # after closing our stream (Pa_Terminate would kill it anyway)
                    self._reinit()
                name, rate = self._query()
            log.info("output device: %s", name)
            stream = self._open(rate)  # raises -> stays closed, next poll retries
            latency = float(getattr(stream, "latency", 0.0) or 0.0)
            with self._lock:
                if not self._closed:
                    self._stream = stream
                    self._rate = float(rate)
                    self._latency = latency
                    self._name = name
                    self._watched = watched
                    return
            _close_stream(stream)  # close() ran meanwhile

    def _detach(self) -> None:
        """Swap the current stream out under the lock, then close it outside the lock."""
        with self._lock:
            old = self._stream
            self._stream = None
            self._name = ""  # forces a retry on the next poll if opening fails
            self._buf = np.zeros(0, dtype=np.float32)
            self._pos = 0
        if old is not None:
            _close_stream(old)  # outside _lock: stop() waits for the callback, which takes it

    # -- public API ------------------------------------------------------
    def play(self, clip: Clip, speed: float = 1.0) -> float:
        """Returns real duration (s); 0.0 and nothing played when no stream is open."""
        with self._lock:
            stream, rate = self._stream, self._rate
        if stream is None:
            return 0.0
        if speed != 1.0:
            clip = stretch(clip, speed)
        samples = _resample(clip.samples, clip.sample_rate, int(rate))
        duration = len(samples) / rate
        with self._lock:
            if self._stream is not stream:  # device swapped meanwhile; drop this clip
                return 0.0
            self._buf = samples
            self._pos = 0
            self._play_end = self._monotonic() + duration
        return duration

    def flush(self) -> None:
        with self._lock:
            self._buf = np.zeros(0, dtype=np.float32)
            self._pos = 0

    def busy_remaining(self) -> float:
        """Real seconds left; bounded by wall clock so a stalled callback can't keep us busy."""
        with self._lock:
            buffered = max(0, len(self._buf) - self._pos) / self._rate
            if buffered <= 0:
                return 0.0
            return min(buffered, max(0.0, self._play_end - self._monotonic()))

    def device_name(self) -> str:
        with self._lock:
            return self._name

    def latency_s(self) -> float:
        with self._lock:
            base = self._latency if self._stream is not None else 0.0
            name = self._name
        return base + self._cfg.device_offsets_ms.get(name, 0) / 1000

    def adjust_offset(self, delta_ms: int) -> int:
        name = self.device_name()
        new = self._cfg.device_offsets_ms.get(name, 0) + int(delta_ms)
        self._cfg.device_offsets_ms[name] = new
        save_device_offset(self._config_path, name, new)
        return new

    def close(self) -> None:
        with self._lock:
            self._closed = True
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        with self._lock:
            stream = self._stream
            self._stream = None
        if stream is not None:
            _close_stream(stream)
