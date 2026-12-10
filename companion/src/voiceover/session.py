"""Session orchestration: subtitles -> lookahead generator -> planner -> voice output."""

from __future__ import annotations

import bisect
import hashlib
import json
import logging
import queue
import threading
import time
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlparse

import httpx

from voiceover.cache import AudioCache
from voiceover.clock import PlaybackClock, PlaybackState
from voiceover.config import Config
from voiceover.generator import Generator
from voiceover.identify.filename import resolve_filename
from voiceover.identify.media import guess_media, lookup_stremio_id
from voiceover.planner import Planner
from voiceover.subs.clean import clean_cues
from voiceover.subs.fetch import download, list_vietnamese, rank
from voiceover.subs.parse import Cue, parse_subtitles
from voiceover.tts.engine import TTSEngine

log = logging.getLogger(__name__)

_SUB_EXTS = {".srt", ".vtt", ".ass", ".ssa", ".sub"}
OSD_SEARCHING = "Đang tìm phụ đề tiếng Việt…"
OSD_LOADED = "Đã tải phụ đề: {}"
OSD_NOT_FOUND = "Không tìm thấy phụ đề tiếng Việt — hãy chọn phụ đề trong IINA"
OSD_USING = "Đang dùng phụ đề: {}"
OSD_ENABLED = "Thuyết minh: bật"
OSD_DISABLED = "Thuyết minh: tắt"
OSD_VOICE = "Giọng đọc: {}"
OSD_NO_CUES = "Phụ đề không có câu nào để đọc"

TICK_S = 0.02
HEARTBEAT_TIMEOUT_S = 3.0
SPEAKING_LEAD_S = 0.3
_UNSET: Any = object()  # no /state seen yet in this film


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def _spawn_thread(fn: Callable[[], None]) -> None:
    threading.Thread(target=fn, name="voiceover-subs", daemon=True).start()


class Session:
    """Long-lived controller; one film at a time (start -> on_state/tick ... -> stop)."""

    def __init__(
        self,
        cfg: Config,
        output: Any,
        client: httpx.Client,
        *,
        engine: TTSEngine | None = None,
        cache: AudioCache | None = None,
        now: Callable[[], float] = time.monotonic,
        spawn: Callable[[Callable[[], None]], None] = _spawn_thread,
        generator_factory: Callable[..., Any] = Generator,
        save_voice: Callable[[str], None] | None = None,
    ) -> None:
        self._cfg = cfg
        self._output = output
        self._client = client
        self._engine = engine
        self._cache = cache if cache is not None else AudioCache(cfg.cache_dir)
        self._now = now
        self._spawn = spawn
        self._gen_factory = generator_factory
        self._save_voice = save_voice  # persists a voice choice (config.toml); None in tests
        self._push_enabled: bool | None = None  # menu bar toggle, sent once to the player
        self._lock = threading.RLock()
        # Generator stop()/start() run on one background thread, in order: never on an
        # HTTP thread (stop() may join a synthesis for seconds), and an old generator is
        # always stopped before a newer one starts (no concurrent synthesis).
        self._jobs: queue.Queue[tuple[Any, Any]] = queue.Queue()
        self._lifecycle: threading.Thread | None = None
        self._osd: list[str] = []
        self._epoch = 0
        self._loop_stop = threading.Event()
        self._loop: threading.Thread | None = None
        self._voice_req = ""  # voice the player asked for; "" = cfg.voice
        self._reset_film()

    def _reset_film(self) -> None:
        self._clock = PlaybackClock()
        self._cues: list[Cue] = []
        self._starts: list[float] = []
        self._sha = ""
        self._planner: Planner | None = None
        self._generator: Any = None
        # sub_file from the first /state is a baseline (preselected/sidecar): only a later
        # change means the user picked a subtitle for us.
        self._sub_seen: Any = _UNSET
        self._own_sub: str | None = None  # file we saved for IINA to display
        self._show_sub: str | None = None  # pending: tell the plugin to load it
        self._manual = False
        self._film_url: str | None = None
        self._film: str | None = None  # file name, for the menu bar
        self._enabled: bool | None = None
        self._last_state_at: float | None = None
        self._stale = False

    # -- read-only views -------------------------------------------------
    @property
    def engine_name(self) -> str:
        engine = self._engine
        return engine.name if engine is not None else "loading"

    @property
    def generator(self) -> Any:
        return self._generator

    @property
    def duck_ratio(self) -> float:
        return self._cfg.duck_ratio

    # -- lifecycle -------------------------------------------------------
    def set_engine(self, engine: TTSEngine) -> None:
        """Engine finished loading: start a generator for already-loaded cues."""
        with self._lock:
            voiced = self._voiced(engine)
            self._engine = voiced
            if voiced is not engine:
                self._persist_voice(voiced)
            if self._cues and self._generator is None:
                self._generator = self._new_generator()
                self._swap_generators(None, self._generator)

    def _voiced(self, engine: TTSEngine) -> TTSEngine:
        with_voice = getattr(engine, "with_voice", None)
        return with_voice(self._voice_req or self._cfg.voice) if with_voice is not None else engine

    def _persist_voice(self, engine: TTSEngine) -> None:
        voice = getattr(engine, "voice", None)
        if not voice or voice == self._cfg.voice:
            return
        self._cfg.voice = voice
        if self._save_voice is not None:
            try:
                self._save_voice(voice)
            except Exception as e:  # noqa: BLE001 - a read-only config must not break playback
                log.warning("cannot save voice %r: %s", voice, e)

    def set_voice(self, voice: str) -> None:
        """Player or menu picked a voice: upcoming lines are re-synthesized in it, and it is
        saved as the default. Empty or unknown names change nothing."""
        with self._lock:
            if not voice or voice == self.voice:
                return
            self._voice_req = voice
            engine = self._engine
            if engine is None:
                return  # applied by set_engine
            new = self._voiced(engine)
            if new is engine:
                return
            self._engine = new
            self._persist_voice(new)
            log.info("voice changed: %s", new.name)
            self._osd.append(OSD_VOICE.format(getattr(new, "voice", new.name)))
            if self._cues:
                old = self._generator
                self._generator = self._new_generator()
                self._swap_generators(old, self._generator)

    @property
    def voice(self) -> str:
        engine = self._engine
        v = getattr(engine, "voice", None) if engine is not None else None
        return v or self._voice_req or self._cfg.voice

    def voices(self) -> list[tuple[str, str]]:
        """``[(label, name), ...]`` the loaded engine offers; empty while loading."""
        fn = getattr(self._engine, "voices", None)
        try:
            return list(fn()) if fn is not None else []
        except Exception:  # noqa: BLE001
            return []

    def request_enabled(self, enabled: bool) -> None:
        """Menu bar toggle: the next /state reply tells the player to switch."""
        with self._lock:
            self._push_enabled = bool(enabled)

    def take_enabled_push(self) -> bool | None:
        with self._lock:
            v, self._push_enabled = self._push_enabled, None
            return v

    def status(self) -> dict[str, Any]:
        """Snapshot for the menu bar."""
        with self._lock:
            engine = self._engine
            st = self._clock.state
            return {
                "engine_ready": engine is not None,
                "engine": engine.name if engine is not None else "loading",
                "voice": self.voice,
                "film": self._film,
                "playing": st is not None and not self._stale,
                "enabled": self._enabled if self._push_enabled is None else self._push_enabled,
                "has_subtitles": bool(self._cues),
            }

    def start(self, url: str, title: str | None) -> None:
        log.info("session: %s", title or url)
        with self._lock:
            self._stop_locked()
            epoch = self._epoch  # captured in the same critical section as the increment
            self._film_url = url
            self._film = title or None
            self._osd.append(OSD_SEARCHING)
        self._spawn(lambda: self._find_subtitles(epoch, url, title))

    def start_with_cues(self, url: str, title: str | None, cues: list[Cue], source: str) -> None:
        """A player that brings its own subtitles (the browser extension): no search."""
        cleaned = clean_cues(cues)
        log.info("session with %d player subtitles (%d readable): %s", len(cues), len(cleaned), title or url)
        with self._lock:
            self._stop_locked()
            epoch = self._epoch
            self._film_url = url
            self._film = title or None
            if not cleaned:
                self._osd.append(OSD_NO_CUES)
                return
        key = json.dumps([[c.start, c.end, c.text] for c in cleaned], ensure_ascii=False).encode("utf-8")
        self._install(cleaned, _sha(key), epoch=epoch, manual=True, osd=OSD_USING.format(source))

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()

    def _stop_locked(self) -> None:
        self._epoch += 1
        old = self._generator
        self._reset_film()
        self._osd.clear()
        self._output.flush()
        self._swap_generators(old, None)

    # -- generator lifecycle (background) ---------------------------------
    def _swap_generators(self, old: Any, new: Any) -> None:
        """Queue: stop ``old`` (may block), then start ``new`` if it is still current."""
        if old is None and new is None:
            return
        self._jobs.put((old, new))
        if self._lifecycle is None:
            self._lifecycle = threading.Thread(
                target=self._run_lifecycle, name="voiceover-gen-lifecycle", daemon=True
            )
            self._lifecycle.start()

    def _run_lifecycle(self) -> None:
        while True:
            old, new = self._jobs.get()
            try:
                if old is not None:
                    old.stop()
                if new is not None:
                    with self._lock:
                        current = new is self._generator
                    if current:
                        new.start()
            except Exception:  # noqa: BLE001 - keep serving later swaps
                log.exception("generator swap failed")
            finally:
                self._jobs.task_done()

    def drain(self) -> None:
        """Wait until queued generator stop/start work is done (tests, shutdown)."""
        self._jobs.join()

    def start_loop(self) -> None:
        if self._loop is not None:
            return
        self._loop_stop.clear()
        self._loop = threading.Thread(target=self._run_loop, name="voiceover-playback", daemon=True)
        self._loop.start()

    def close(self) -> None:
        self._loop_stop.set()
        if self._loop is not None:
            self._loop.join(timeout=2)
            self._loop = None
        self.stop()
        if self._lifecycle is not None:
            done = threading.Thread(target=self.drain, daemon=True)
            done.start()
            done.join(timeout=5)

    def _run_loop(self) -> None:
        while not self._loop_stop.wait(TICK_S):
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - the loop must never die
                log.exception("playback tick failed")

    # -- subtitles -------------------------------------------------------
    def _find_subtitles(self, epoch: int, url: str, title: str | None) -> None:
        try:
            found = self._fetch_subtitles(url, title)
        except Exception:  # noqa: BLE001 - any failure means "not found"
            log.exception("subtitle search failed")
            found = None
        with self._lock:
            if epoch != self._epoch or self._manual:
                return  # session changed, or the user picked a file meanwhile
            if found is None:
                self._osd.append(OSD_NOT_FOUND)
                return
        cues, sha, name, data = found
        if self._install(cues, sha, epoch=epoch, manual=False, osd=OSD_LOADED.format(name)):
            path = self._save_for_display(sha, name, data)
            if path is not None:
                with self._lock:
                    if epoch == self._epoch:
                        self._own_sub = self._show_sub = path

    def _save_for_display(self, sha: str, name: str, data: bytes) -> str | None:
        """Write the downloaded subtitle where IINA can load it; None on failure."""
        ext = Path(name).suffix.lower()
        if ext not in _SUB_EXTS:
            ext = ".srt"
        path = Path(self._cfg.cache_dir) / "subs" / f"{sha[:16]}{ext}"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                tmp = path.with_suffix(path.suffix + ".tmp")
                tmp.write_bytes(data)
                tmp.replace(path)
        except OSError as e:
            log.warning("cannot save subtitle for display: %s", e)
            return None
        return str(path)

    def take_sub_to_show(self) -> str | None:
        """Path of a downloaded subtitle the player should load and select, once."""
        with self._lock:
            path, self._show_sub = self._show_sub, None
        return path

    def _fetch_subtitles(self, url: str, title: str | None) -> tuple[list[Cue], str, str, bytes] | None:
        filename = resolve_filename(url, title, self._client)
        if not filename:
            log.info("no filename for %s", url)
            return None
        with self._lock:
            if self._film_url == url:
                self._film = Path(filename).stem
        guess = guess_media(filename)
        if guess is None:
            log.info("could not guess media from %r", filename)
            return None
        stremio_id = lookup_stremio_id(guess, self._client)
        if stremio_id is None:
            log.info("no stremio id for %r", guess)
            return None
        for entry in rank(list_vietnamese(guess.kind, stremio_id, self._client), filename):
            try:
                data = download(entry, self._client)
                cues = clean_cues(parse_subtitles(data, entry.file_name))
            except Exception as e:  # noqa: BLE001 - try the next candidate
                log.warning("subtitle %s unusable: %s", entry.id, e)
                continue
            if cues:
                return cues, _sha(data), entry.file_name or entry.release_name or entry.id, data
        return None

    def _load_manual(self, path: str) -> None:
        with self._lock:
            epoch = self._epoch
        if path.startswith(("http://", "https://")):
            self._spawn(lambda: self._load_manual_now(epoch, path))  # network: off the HTTP thread
        else:
            self._load_manual_now(epoch, path)

    def _load_manual_now(self, epoch: int, path: str) -> None:
        remote = path.startswith(("http://", "https://"))
        name = (PurePosixPath(urlparse(path).path).name or path) if remote else Path(path).name
        try:
            if remote:
                r = self._client.get(path)
                r.raise_for_status()
                data = r.content
            else:
                data = Path(path).read_bytes()
            cues = clean_cues(parse_subtitles(data, name))
        except Exception as e:  # noqa: BLE001
            log.warning("cannot use subtitle file %s: %s", path, e)
            return
        if not cues:
            log.warning("subtitle file %s has no readable cues", path)
            return
        self._install(cues, _sha(data), epoch=epoch, manual=True, osd=OSD_USING.format(name))

    def _new_generator(self) -> Any:
        if self._engine is None:
            return None
        gen = self._gen_factory(self._cues, self._sha, self._engine, self._cache, self._cfg)
        st = self._clock.state
        gen.set_position(self._clock.media_time(self._now()) - st.sub_delay if st is not None else 0.0)
        return gen

    def _install(self, cues: list[Cue], sha: str, *, epoch: int, manual: bool, osd: str) -> bool:
        """Swap in new cues/planner/generator and queue ``osd``. False if the session moved on."""
        with self._lock:
            if epoch != self._epoch or (self._manual and not manual):
                return False
            old = self._generator
            self._cues = cues
            self._starts = [c.start for c in cues]
            self._sha = sha
            self._manual = self._manual or manual
            self._planner = Planner(cues, self._cfg.max_lag_s)
            st = self._clock.state
            if st is not None:
                self._planner.reset(self._clock.media_time(self._now()) - st.sub_delay)
            self._output.flush()
            self._generator = self._new_generator()
            self._swap_generators(old, self._generator)
            self._osd.append(osd)
        return True

    # -- player reports --------------------------------------------------
    def on_state(
        self, st: PlaybackState, sub_file: str | None, enabled: bool, now: float | None = None
    ) -> tuple[bool, list[str]]:
        now = self._now() if now is None else now
        with self._lock:
            changed = (
                self._sub_seen is not _UNSET and sub_file != self._sub_seen and sub_file != self._own_sub
            )
            self._sub_seen = sub_file
        if changed and sub_file:
            self._load_manual(sub_file)
        with self._lock:
            prev = self._clock.state
            was_enabled = self._enabled
            resumed = self._stale
            self._last_state_at = now
            self._stale = False
            self._enabled = enabled
            if was_enabled is not None and enabled != was_enabled:
                self._osd.append(OSD_ENABLED if enabled else OSD_DISABLED)

            is_seek = self._clock.update(st, now)
            media = self._clock.media_time(now)
            if (
                is_seek
                or prev is None
                or resumed
                or (enabled and was_enabled is False)
                or (prev is not None and prev.sub_delay != st.sub_delay)
            ):
                if self._planner is not None:
                    self._planner.reset(media - st.sub_delay)
            if is_seek or not enabled or (st.paused and not (prev is not None and prev.paused)):
                self._output.flush()
            if self._generator is not None:
                self._generator.set_position(media - st.sub_delay)

            speaking = enabled and not st.paused and self._speaking(now)
            osd, self._osd = self._osd, []
        return speaking, osd

    def adjust_offset(self, delta_ms: int) -> tuple[str, int]:
        offset = self._output.adjust_offset(delta_ms)
        return self._output.device_name(), offset

    # -- playback --------------------------------------------------------
    # Planner times are media seconds: real seconds (latency, busy) scale by speed; a clip's
    # 1x duration equals the media time it spans (output.play stretches it by speed).
    def _ready(self) -> Callable[[int], float | None]:
        gen = self._generator

        def ready(i: int) -> float | None:
            c = gen.get(i) if gen is not None else None
            return c.duration if c is not None else None

        return ready

    def _speaking(self, now: float) -> bool:
        if self._output.busy_remaining() > 0:
            return True
        st = self._clock.state
        if self._planner is None or st is None:
            return False
        t = self._clock.media_time(now) + self._output.latency_s() * st.speed
        due = self._planner.next_due(t, st.sub_delay)
        if due is None or due - t >= SPEAKING_LEAD_S:
            return False
        i = bisect.bisect_left(self._starts, due - st.sub_delay - 1e-9)
        return i < len(self._cues) and self._ready()(self._cues[i].index) is not None

    def tick(self, now: float | None = None) -> None:
        now = self._now() if now is None else now
        with self._lock:
            st = self._clock.state
            if st is None or self._last_state_at is None or self._stale:
                return
            if now - self._last_state_at > HEARTBEAT_TIMEOUT_S:
                log.info("no player report for %.1f s; pausing voice", now - self._last_state_at)
                self._stale = True
                self._output.flush()
                return
            if not self._enabled or st.paused or self._planner is None:
                return
            t = self._clock.media_time(now) + self._output.latency_s() * st.speed
            voice_free_at = t + self._output.busy_remaining() * st.speed
            for d in self._planner.tick(t, st.sub_delay, voice_free_at, self._ready()):
                if d.action != "play":
                    log.debug("skip cue %d at t=%.2f", d.cue_index, t)
                    continue
                c = self._generator.get(d.cue_index) if self._generator is not None else None
                if c is None:
                    continue
                if self._output.play(c, speed=st.speed) == 0.0:
                    log.debug("cue %d not played (no output device)", d.cue_index)
