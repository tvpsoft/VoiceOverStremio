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
