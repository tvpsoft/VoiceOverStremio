import hashlib
import json

import httpx
import numpy as np
import pytest

from voiceover.clock import PlaybackState
from voiceover.config import Config
from voiceover.session import (
    OSD_DISABLED,
    OSD_ENABLED,
    OSD_NO_CUES,
    OSD_NOT_FOUND,
    OSD_SEARCHING,
    Session,
)
from voiceover.subs.parse import Cue
from voiceover.tts.engine import Clip

SR = 16000
VIDEO_URL = "http://example.test/Movie.2019.1080p.WEB-DL-GRP.mkv"
SUB_URL = "https://subs.example.test/file/1"
SRT = (
    "1\n00:00:10,000 --> 00:00:12,000\nXin chào\n\n"
    "2\n00:00:20,000 --> 00:00:22,000\n♪ nhạc ♪\n\n"
    "3\n00:00:30,000 --> 00:00:32,000\nTạm biệt\n\n"
    "4\n00:01:40,000 --> 00:01:42,000\nCâu sau khi tua\n"
).encode()


def clip(seconds=1.0):
    return Clip(np.zeros(int(SR * seconds), dtype=np.float32), SR)


class FakeOutput:
    def __init__(self):
        self.played = []
        self.flushes = 0
        self.busy = 0.0
        self.offset = 0

    def play(self, c, speed=1.0):
        self.played.append((c, speed))
        return c.duration / speed

    def flush(self):
        self.flushes += 1
        self.busy = 0.0

    def busy_remaining(self):
        return self.busy

    def latency_s(self):
        return 0.0

    def device_name(self):
        return "Fake Speakers"

    def adjust_offset(self, delta_ms):
        self.offset += delta_ms
        return self.offset


class FakeGenerator:
    def __init__(self, cues, sub_sha, engine, cache, cfg):
        self.cues = cues
        self.sha = sub_sha
        self.engine = engine
        self.started = False
        self.stopped = False
        self.positions = []
        self.clips = {c.index: clip() for c in cues}  # everything ready

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True

    def set_position(self, t):
        self.positions.append(t)

    def get(self, i):
        return self.clips.get(i)


class FakeEngine:
    name = "fake-engine"


def http_client(subtitles=None, sub_bytes=SRT):
    if subtitles is None:
        subtitles = [
            {"id": "1", "url": SUB_URL, "lang": "vie", "subtitleFileName": "Movie.2019.srt",
             "movieReleaseName": "Movie 2019"},
        ]

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "cinemeta" in url:
            return httpx.Response(200, json={"metas": [{"id": "tt1234567", "releaseInfo": "2019"}]})
        if "opensubtitles" in url:
            return httpx.Response(200, content=json.dumps({"subtitles": subtitles}).encode())
        if url == SUB_URL:
            return httpx.Response(200, content=sub_bytes)
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture
def make_session(tmp_path):
    made = []

    def build(engine=FakeEngine(), **kw):
        out = FakeOutput()
        s = Session(
            Config(cache_dir=tmp_path / "cache"),
            out,
            kw.pop("client", None) or http_client(),
            engine=engine,
            cache=None,
            now=lambda: 0.0,
            spawn=kw.pop("spawn", lambda fn: fn()),  # sync subtitle search by default
            generator_factory=kw.pop("generator_factory", FakeGenerator),
            **kw,
        )
        made.append(s)
        return s, out

    yield build
    for s in made:
        s.stop()


def state(position, paused=False, speed=1.0, sub_delay=0.0):
    return PlaybackState(position=position, paused=paused, speed=speed, sub_delay=sub_delay)


def test_session_happy_path_downloads_and_osd(make_session):
    s, out = make_session()
    s.start(VIDEO_URL, None)
    speaking, osd = s.on_state(state(0.0), None, True, now=0.0)
    assert osd == [OSD_SEARCHING, "Đã tải phụ đề: Movie.2019.srt"]
    s.drain()
    gen = s.generator
    assert gen.started
    assert [c.text for c in gen.cues] == ["Xin chào", "Tạm biệt", "Câu sau khi tua"]
    assert gen.sha == hashlib.sha256(SRT).hexdigest()[:16]
    assert gen.positions[-1] == 0.0
    s.tick(5.0)
    assert out.played == []
    s.on_state(state(10.0, speed=1.25), None, True, now=10.0)
    s.tick(10.02)
    assert len(out.played) == 1
    assert out.played[0][1] == 1.25


def test_not_found_osd(make_session):
    s, out = make_session(client=http_client(subtitles=[]))
    s.start(VIDEO_URL, None)
    _, osd = s.on_state(state(0.0), None, True, now=0.0)
    assert osd == [OSD_SEARCHING, OSD_NOT_FOUND]
    assert s.generator is None
    assert OSD_NOT_FOUND == "Không tìm thấy phụ đề tiếng Việt — hãy chọn phụ đề trong IINA"


def test_sub_file_switch_reloads_cues(make_session, tmp_path):
    s, out = make_session()
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    old = s.generator
    manual = tmp_path / "Phim.Viet.srt"
    manual.write_bytes(b"1\n00:00:05,000 --> 00:00:06,000\nMot cau khac\n")
    _, osd = s.on_state(state(1.0), str(manual), True, now=1.0)
    assert osd == ["Đang dùng phụ đề: Phim.Viet.srt"]
    s.drain()
    assert old.stopped
    new = s.generator
    assert new is not old and new.started
    assert [c.text for c in new.cues] == ["Mot cau khac"]
    # same file again: no reload, no OSD
    _, osd = s.on_state(state(1.5), str(manual), True, now=1.5)
    assert osd == [] and s.generator is new


def test_disabled_flushes_and_not_speaking(make_session):
    s, out = make_session()
    s.start(VIDEO_URL, None)
    _, osd = s.on_state(state(9.0), None, True, now=0.0)
    assert OSD_ENABLED not in osd  # first state: no toggle message
    out.busy = 1.0
    before = out.flushes
    speaking, osd = s.on_state(state(10.0), None, False, now=1.0)
    assert speaking is False
    assert osd == [OSD_DISABLED]
    assert out.flushes == before + 1
    s.tick(1.1)
    assert out.played == []
    _, osd = s.on_state(state(10.2), None, True, now=1.2)
    assert osd == [OSD_ENABLED]


def test_seek_flushes_output(make_session):
    s, out = make_session()
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    flushes = out.flushes
    s.on_state(state(99.0), None, True, now=1.0)  # predicted 1.0 -> seek
    assert out.flushes == flushes + 1
    assert s.generator.positions[-1] == 99.0
    s.tick(2.0)  # media time 100.0: only the cue at 100 s is due
    assert len(out.played) == 1
    assert out.played[0][0] is s.generator.clips[2]


def test_heartbeat_timeout_pauses(make_session):
    s, out = make_session()
    s.start(VIDEO_URL, None)
    s.on_state(state(9.0), None, True, now=0.0)
    flushes = out.flushes
    s.tick(3.5)  # no /state for > 3 s; cue at 10 s would be due
    assert out.flushes == flushes + 1
    assert out.played == []
    s.tick(3.6)
    assert out.flushes == flushes + 1  # flushed once, then idle


def test_osd_messages_delivered_once(make_session):
    s, out = make_session()
    s.start(VIDEO_URL, None)
    _, first = s.on_state(state(0.0), None, True, now=0.0)
    _, second = s.on_state(state(0.5), None, True, now=0.5)
    assert len(first) == 2
    assert second == []


def test_engine_ready_later_starts_generator(make_session):
    s, out = make_session(engine=None)
    assert s.engine_name == "loading"
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    assert s.generator is None
    s.set_engine(FakeEngine())
    s.drain()
    assert s.engine_name == "fake-engine"
    assert s.generator.started and len(s.generator.cues) == 3


def test_speaking_when_cue_imminent(make_session):
    s, out = make_session()
    s.start(VIDEO_URL, None)
    speaking, _ = s.on_state(state(5.0), None, True, now=0.0)
    assert speaking is False
    speaking, _ = s.on_state(state(9.8), None, True, now=4.8)
    assert speaking is True


def test_stop_flushes_and_clears(make_session):
    s, out = make_session()
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    gen = s.generator
    before = out.flushes
    s.stop()
    s.drain()
    assert gen.stopped and s.generator is None
    assert out.flushes == before + 1


class BlockingStopGenerator(FakeGenerator):
    release = None  # threading.Event set by the test

    def stop(self):
        self.release.wait(5)
        super().stop()


def test_state_not_blocked_by_generator_stop(make_session, tmp_path):
    import threading
    import time

    BlockingStopGenerator.release = threading.Event()
    s, out = make_session(generator_factory=BlockingStopGenerator)
    try:
        s.start(VIDEO_URL, None)
        s.on_state(state(0.0), None, True, now=0.0)
        old = s.generator
        manual = tmp_path / "x.srt"
        manual.write_bytes(b"1\n00:00:05,000 --> 00:00:06,000\nMot cau\n")
        t0 = time.monotonic()
        _, osd = s.on_state(state(0.5), str(manual), True, now=0.5)  # swaps generators
        s.start(VIDEO_URL, None)  # /session also retires a generator
        s.on_state(state(1.0), None, True, now=1.0)
        assert time.monotonic() - t0 < 1.0
        assert osd == ["Đang dùng phụ đề: x.srt"]
        assert not old.stopped  # still blocked in the background
    finally:
        BlockingStopGenerator.release.set()
    s.drain()
    assert old.stopped
    assert s.generator.started


def _deferred_session(make_session):
    pending = []
    s, out = make_session(spawn=pending.append)
    return s, out, pending


def test_concurrent_starts_only_latest_installs(make_session):
    s, out, pending = _deferred_session(make_session)
    s.start(VIDEO_URL, None)
    s.start(VIDEO_URL, None)
    for job in pending:
        job()
    s.drain()
    _, osd = s.on_state(state(0.0), None, True, now=0.0)
    assert osd == [OSD_SEARCHING, "Đã tải phụ đề: Movie.2019.srt"]  # one install, one OSD


def test_stale_worker_osd_not_leaked_into_new_session(make_session):
    s, out, pending = _deferred_session(make_session)
    s.start(VIDEO_URL, None)
    old_worker = pending.pop()
    s.start(VIDEO_URL, None)  # new film before the old search finished
    old_worker()
    _, osd = s.on_state(state(0.0), None, True, now=0.0)
    assert osd == [OSD_SEARCHING]
    assert s.generator is None


def test_speed_units_are_media_seconds(make_session):
    s, out = make_session()
    out.latency_s = lambda: 0.1  # real seconds
    s.start(VIDEO_URL, None)
    s.on_state(state(5.0, speed=2.0), None, True, now=0.0)
    calls = []
    real_tick = s._planner.tick

    def spy(t, sub_delay, voice_free_at, ready):
        calls.append((t, voice_free_at, ready(0)))
        return real_tick(t, sub_delay, voice_free_at, ready)

    s._planner.tick = spy
    out.busy = 1.0  # 1 real second of voice left at 2x = 2 media seconds
    s.tick(1.0)  # media 7.0
    t, voice_free_at, d = calls[-1]
    assert t == pytest.approx(7.0 + 0.1 * 2.0)
    assert voice_free_at == pytest.approx(t + 2.0)
    assert d == pytest.approx(1.0)  # 1 s clip at 1x = 1 media second (played stretched)


def test_generator_window_follows_sub_delay(tmp_path):
    from voiceover.cache import AudioCache
    from voiceover.generator import Generator
    import time as _time

    srt = "1\n00:01:36,000 --> 00:01:38,000\nCâu chín sáu\n".encode()

    class Engine:
        name = "fake-synth"

        def synthesize(self, text):
            return clip(0.5)

    now = {"t": 0.0}
    s = Session(Config(cache_dir=tmp_path), FakeOutput(), http_client(sub_bytes=srt), engine=Engine(),
                cache=AudioCache(tmp_path), now=lambda: now["t"], spawn=lambda fn: fn(),
                generator_factory=Generator)
    try:
        s.start(VIDEO_URL, None)
        s.on_state(state(0.0, sub_delay=5.0), None, True, now=0.0)
        now["t"] = 1.0
        s.on_state(state(100.0, sub_delay=5.0), None, True, now=1.0)  # seek; cue eff 101
        s.drain()
        deadline = _time.monotonic() + 2.0
        while s.generator.get(0) is None and _time.monotonic() < deadline:
            _time.sleep(0.005)
        assert s.generator.get(0) is not None
    finally:
        s.close()


def test_preselected_sub_file_is_baseline_not_switched(make_session, tmp_path):
    s, out = make_session()
    x = tmp_path / "English.srt"
    x.write_bytes(b"1\n00:00:05,000 --> 00:00:06,000\nHello\n")
    y = tmp_path / "Viet.srt"
    y.write_bytes(b"1\n00:00:05,000 --> 00:00:06,000\nXin chao\n")
    s.start(VIDEO_URL, None)
    _, osd = s.on_state(state(0.0), str(x), True, now=0.0)
    assert osd == [OSD_SEARCHING, "Đã tải phụ đề: Movie.2019.srt"]
    s.drain()
    auto = s.generator
    assert [c.text for c in auto.cues] == ["Xin chào", "Tạm biệt", "Câu sau khi tua"]
    _, osd = s.on_state(state(0.5), str(x), True, now=0.5)
    assert osd == [] and s.generator is auto
    _, osd = s.on_state(state(1.0), str(y), True, now=1.0)
    assert osd == ["Đang dùng phụ đề: Viet.srt"]
    s.drain()
    assert [c.text for c in s.generator.cues] == ["Xin chao"]


def test_http_sub_file_fetched_with_shared_client(make_session):
    manual_url = "https://subs.example.test/dl/Phim.Viet.srt"
    seen = []

    def handler(request):
        seen.append(str(request.url))
        if str(request.url) == manual_url:
            return httpx.Response(200, content=b"1\n00:00:05,000 --> 00:00:06,000\nTai tu mang\n")
        return httpx.Response(404)

    s, out = make_session(client=httpx.Client(transport=httpx.MockTransport(handler)))
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    _, osd = s.on_state(state(0.5), manual_url, True, now=0.5)
    assert manual_url in seen
    assert osd == ["Đang dùng phụ đề: Phim.Viet.srt"]
    s.drain()
    assert [c.text for c in s.generator.cues] == ["Tai tu mang"]


def test_found_subtitle_is_offered_to_player_once(make_session, tmp_path):
    s, _ = make_session()
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    path = s.take_sub_to_show()
    assert path is not None and path.endswith(".srt")
    assert path.startswith(str(tmp_path / "cache" / "subs"))
    with open(path, "rb") as f:
        assert f.read() == SRT
    assert s.take_sub_to_show() is None  # only once


def test_own_displayed_subtitle_is_not_a_manual_switch(make_session):
    s, _ = make_session()
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    gen = s.generator
    path = s.take_sub_to_show()
    _, osd = s.on_state(state(0.5), path, True, now=0.5)  # IINA selected our file
    assert osd == [] and s.generator is gen


def test_no_subtitle_offered_when_not_found(make_session):
    s, _ = make_session(client=http_client(subtitles=[]))
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    assert s.take_sub_to_show() is None


class VoicedEngine:
    """Fake engine whose voice can be switched, like VieNeuEngine."""

    known = {"Hải Đăng", "Mai Anh", "Trúc Ly"}

    def __init__(self, voice="Hải Đăng"):
        self.voice = voice
        self.name = f"fake-{voice}"

    def with_voice(self, voice):
        if voice == self.voice or voice not in self.known:
            return self
        return VoicedEngine(voice)


def test_voice_change_restarts_generator_with_new_voice(make_session):
    s, _ = make_session(engine=VoicedEngine())
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    old = s.generator
    s.set_voice("Mai Anh")
    assert s.engine_name == "fake-Mai Anh"
    assert s.generator is not old and s.generator.engine.voice == "Mai Anh"
    _, osd = s.on_state(state(0.5), None, True, now=0.5)
    assert "Giọng đọc: Mai Anh" in osd


def test_same_or_unknown_voice_changes_nothing(make_session):
    s, _ = make_session(engine=VoicedEngine())
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    gen = s.generator
    s.set_voice("Hải Đăng")
    s.set_voice("Không Có")
    assert s.generator is gen and s.engine_name == "fake-Hải Đăng"


def test_empty_voice_changes_nothing(make_session):
    s, _ = make_session(engine=VoicedEngine())
    s.set_voice("Trúc Ly")
    assert s.engine_name == "fake-Trúc Ly"
    s.set_voice("")
    assert s.engine_name == "fake-Trúc Ly" and s.voice == "Trúc Ly"


def test_voice_choice_is_saved(make_session):
    saved = []
    s, _ = make_session(engine=VoicedEngine(), save_voice=saved.append)
    s.set_voice("Mai Anh")
    s.set_voice("Không Có")
    assert saved == ["Mai Anh"]


def test_status_and_enabled_push(make_session):
    s, _ = make_session(engine=VoicedEngine())
    assert s.status()["playing"] is False and s.status()["film"] is None
    s.start(VIDEO_URL, None)
    s.on_state(state(0.0), None, True, now=0.0)
    st = s.status()
    assert st["film"] == "Movie.2019.1080p.WEB-DL-GRP" and st["playing"] and st["enabled"] is True
    assert st["voice"] == "Hải Đăng" and st["has_subtitles"]
    s.request_enabled(False)
    assert s.status()["enabled"] is False
    assert s.take_enabled_push() is False
    assert s.take_enabled_push() is None


def test_voice_requested_before_engine_loads_is_applied(make_session):
    s, _ = make_session(engine=None)
    s.set_voice("Mai Anh")
    s.set_engine(VoicedEngine())
    assert s.engine_name == "fake-Mai Anh"


def test_start_with_cues_installs_without_searching(make_session):
    client = http_client()
    s, out = make_session(client=client)
    cues = [Cue(0, 1.0, 2.0, "Xin chào"), Cue(1, 3.0, 4.0, "[nhạc]"), Cue(2, 5.0, 6.0, "Tạm biệt")]
    s.start_with_cues("https://www.youtube.com/watch?v=abc", "Video hay", cues, "YouTube: Tiếng Việt")
    _, osd = s.on_state(state(0.0), None, True, now=0.0)
    assert osd == ["Đang dùng phụ đề: YouTube: Tiếng Việt"]
    s.drain()
    assert [c.text for c in s.generator.cues] == ["Xin chào", "Tạm biệt"]
    assert s.status()["film"] == "Video hay"
    assert s.take_sub_to_show() is None  # the browser shows its own captions


def test_start_with_cues_same_cues_same_sha(make_session):
    s, _ = make_session()
    cues = [Cue(0, 1.0, 2.0, "Một"), Cue(1, 3.0, 4.0, "Hai")]
    s.start_with_cues("u", "t", cues, "x")
    sha1 = s.generator.sha
    s.start_with_cues("u", "t", list(cues), "x")
    assert s.generator.sha == sha1 and len(sha1) == 16


def test_start_with_no_readable_cues_says_not_found(make_session):
    s, _ = make_session()
    s.start_with_cues("u", "t", [Cue(0, 1.0, 2.0, "♪")], "x")
    _, osd = s.on_state(state(0.0), None, True, now=0.0)
    assert osd == [OSD_NO_CUES]
    assert s.generator is None
