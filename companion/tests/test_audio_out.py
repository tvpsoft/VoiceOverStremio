import numpy as np
import pytest

from voiceover.audio_out import VoiceOutput
from voiceover.config import Config, load_config
from voiceover.tts.engine import Clip


class FakeStream:
    def __init__(self, samplerate, callback, latency=0.05):
        self.samplerate = samplerate
        self.callback = callback
        self.latency = latency
        self.started = False
        self.closed = False

    def start(self):
        self.started = True

    def stop(self):
        self.started = False

    def close(self):
        self.closed = True


class Env:
    def __init__(self, name="Speakers", rate=48000.0):
        self.device = (name, rate)
        self.streams = []

    def factory(self, samplerate, callback):
        s = FakeStream(samplerate, callback)
        self.streams.append(s)
        return s

    def query(self):
        return self.device


def make(cfg=None, env=None, path=None):
    env = env or Env()
    out = VoiceOutput(
        cfg or Config(),
        config_path=path,
        stream_factory=env.factory,
        device_query=env.query,
        monitor_interval=0,
    )
    return out, env


def pull(stream, frames):
    buf = np.zeros((frames, 1), dtype=np.float32)
    stream.callback(buf, frames, None, None)
    return buf


def tone(seconds, rate=48000):
    return Clip(np.full(int(seconds * rate), 0.5, dtype=np.float32), rate)


def test_busy_remaining_counts_down():
    out, env = make()
    assert out.busy_remaining() == 0.0
    dur = out.play(tone(1.0))
    assert dur == pytest.approx(1.0, abs=0.01)
    assert out.busy_remaining() == pytest.approx(1.0, abs=0.01)
    buf = pull(env.streams[0], 4800)
    assert buf[0, 0] == 0.5
    assert out.busy_remaining() == pytest.approx(0.9, abs=0.01)
    pull(env.streams[0], 48000)
    assert out.busy_remaining() == 0.0
    out.close()


def test_flush_stops_current_clip():
    out, env = make()
    out.play(tone(1.0))
    out.flush()
    assert out.busy_remaining() == 0.0
    assert not pull(env.streams[0], 100).any()
    out.close()


def test_latency_includes_device_offset():
    out, env = make(Config(device_offsets_ms={"AirPods": 180}), Env("AirPods"))
    assert out.device_name() == "AirPods"
    assert out.latency_s() == pytest.approx(0.05 + 0.18)
    out.close()


def test_adjust_offset_persists(tmp_path):
    path = tmp_path / "config.toml"
    out, _ = make(Config(device_offsets_ms={"Speakers": 100}), path=path)
    assert out.adjust_offset(50) == 150
    assert out.adjust_offset(-200) == -50
    assert load_config(path).device_offsets_ms["Speakers"] == -50
    assert out.latency_s() == pytest.approx(0.05 - 0.05)
    out.close()


def test_device_change_reopens_stream():
    cfg = Config(device_offsets_ms={"AirPods": 180})
    out, env = make(cfg)
    out.play(tone(1.0))
    old = env.streams[0]
    env.device = ("AirPods", 24000.0)
    out._check_device()
    assert old.closed
    assert len(env.streams) == 2
    assert env.streams[1].samplerate == 24000
    assert out.device_name() == "AirPods"
    assert out.busy_remaining() == 0.0
    assert out.latency_s() == pytest.approx(0.05 + 0.18)
    out._check_device()  # unchanged -> no reopen
    assert len(env.streams) == 2
    out.close()


def test_play_at_speed_shortens():
    out, _ = make()
    dur = out.play(tone(2.0), speed=2.0)
    assert dur == pytest.approx(1.0, abs=0.1)
    out.close()


def test_resamples_to_stream_rate():
    out, env = make(env=Env(rate=24000.0))
    dur = out.play(tone(1.0, rate=48000))
    assert dur == pytest.approx(1.0, abs=0.01)
    assert out.busy_remaining() == pytest.approx(1.0, abs=0.01)
    out.close()


def test_callback_never_raises():
    out, env = make()
    out.play(tone(0.1))
    env.streams[0].callback(None, 10, None, None)  # bad buffer
    out.close()


def test_no_output_device_does_not_crash():
    env = Env()
    env.device = None

    def query():
        if env.device is None:
            raise RuntimeError("no device")
        return env.device

    env.query = query
    out, env = make(env=env)
    assert out.play(tone(1.0)) == 0.0
    assert out.latency_s() == 0.0
    assert out.busy_remaining() == 0.0
    out.flush()
    env.device = ("Speakers", 48000.0)
    out._check_device()
    assert len(env.streams) == 1
    assert out.device_name() == "Speakers"
    assert out.play(tone(1.0)) == pytest.approx(1.0, abs=0.01)
    out.close()


def test_reopen_failure_retries_next_poll():
    out, env = make()
    out.play(tone(1.0))
    env.device = ("AirPods", 24000.0)
    real = env.factory
    calls = {"n": 0}

    def flaky(rate, cb):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("PortAudioError")
        return real(rate, cb)

    out._factory = flaky
    with pytest.raises(RuntimeError):
        out._check_device()
    assert out.busy_remaining() == 0.0
    out._check_device()
    assert env.streams[-1].samplerate == 24000
    assert out.device_name() == "AirPods"
    out.close()


class FakeClock:
    def __init__(self, t=100.0):
        self.t = t

    def __call__(self):
        return self.t


def test_busy_remaining_bounded_by_wall_clock_when_callback_stalls():
    clock = FakeClock()
    env = Env()
    out = VoiceOutput(Config(), stream_factory=env.factory, device_query=env.query,
                      monitor_interval=0, monotonic_fn=clock)
    out.play(tone(1.0))
    assert out.busy_remaining() == pytest.approx(1.0, abs=0.01)
    clock.t += 0.4  # callback never runs (stalled device)
    assert out.busy_remaining() == pytest.approx(0.6, abs=0.01)
    clock.t += 1.0
    assert out.busy_remaining() == 0.0
    out.close()


class Watched(Env):
    """CoreAudio default-output name + PortAudio re-init are injected."""

    def __init__(self):
        super().__init__("Speakers", 48000.0)
        self.watch = "Speakers"
        self.reinits = 0

    def watch_fn(self):
        return self.watch

    def reinit(self):
        self.reinits += 1


def make_watched(cfg=None):
    env = Watched()
    out = VoiceOutput(cfg or Config(), stream_factory=env.factory, device_query=env.query,
                      default_output_name=env.watch_fn, reinit=env.reinit, monitor_interval=0)
    return out, env


def test_coreaudio_default_change_reinitializes_portaudio():
    out, env = make_watched(Config(device_offsets_ms={"AirPods": 180}))
    assert env.reinits == 0 and len(env.streams) == 1
    # PortAudio's cached default would still say Speakers; CoreAudio sees AirPods
    env.watch = "AirPods"
    order = []
    env.streams[0].close = lambda: order.append("close")
    real_reinit = env.reinit
    env.reinit = lambda: (order.append("reinit"), real_reinit())
    out._reinit = env.reinit
    env.device = ("AirPods", 24000.0)  # what PortAudio reports after re-init
    out._check_device()
    assert order == ["close", "reinit"]
    assert len(env.streams) == 2 and env.streams[1].samplerate == 24000
    assert out.device_name() == "AirPods"
    assert out.latency_s() == pytest.approx(0.05 + 0.18)
    out._check_device()  # unchanged -> nothing
    assert len(env.streams) == 2 and env.reinits == 1
    out.close()


def test_coreaudio_lookup_failure_falls_back_to_portaudio_query():
    out, env = make_watched()
    env.watch = None  # ctypes lookup failed
    env.device = ("AirPods", 24000.0)
    out._check_device()
    assert out.device_name() == "AirPods" and env.reinits == 0
    out.close()


def test_open_start_failure_closes_stream():
    env = Env()

    class Broken(FakeStream):
        def start(self):
            raise RuntimeError("start failed")

    made = []

    def factory(rate, cb):
        s = Broken(rate, cb)
        made.append(s)
        return s

    out = VoiceOutput(Config(), stream_factory=factory, device_query=env.query, monitor_interval=0)
    assert made and made[0].closed
    assert out.play(tone(0.1)) == 0.0
    out.close()


def test_device_swap_concurrent_with_latency_and_play_does_not_raise():
    import threading

    out, env = make(Config(device_offsets_ms={"AirPods": 180}))
    errors = []
    stop = threading.Event()

    def hammer():
        try:
            while not stop.is_set():
                out.latency_s()
                out.play(tone(0.01))
                out.busy_remaining()
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    t = threading.Thread(target=hammer)
    t.start()
    for i in range(300):
        env.device = ("AirPods", 24000.0) if i % 2 else ("Speakers", 48000.0)
        out._check_device()
    stop.set()
    t.join()
    assert errors == []
    out.close()


def test_closed_output_does_not_install_new_stream():
    out, env = make()
    out.close()
    env.device = ("AirPods", 24000.0)
    out._check_device()
    assert len(env.streams) == 1 and out.play(tone(0.1)) == 0.0
