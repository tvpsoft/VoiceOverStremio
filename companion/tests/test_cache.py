import numpy as np

from voiceover.cache import AudioCache
from voiceover.tts.engine import Clip


def test_cache_roundtrip(tmp_path):
    cache = AudioCache(tmp_path)
    samples = (0.5 * np.sin(np.arange(8000) / 10)).astype(np.float32)
    cache.put("sha", "vieneu-v3turbo-Hải Đăng", 3, Clip(samples, 24000))
    got = cache.get("sha", "vieneu-v3turbo-Hải Đăng", 3)
    assert got is not None and got.sample_rate == 24000
    assert got.samples.shape == samples.shape
    assert np.allclose(got.samples, samples, atol=1e-3)
    assert cache.get("sha", "vieneu-v3turbo-Hải Đăng", 4) is None
    assert cache.get("other", "vieneu-v3turbo-Hải Đăng", 3) is None


def test_cache_corrupt_returns_none(tmp_path):
    cache = AudioCache(tmp_path)
    cache.put("s", "e", 0, Clip(np.zeros(100, dtype=np.float32), 16000))
    next(tmp_path.rglob("0.flac")).write_bytes(b"junk")
    assert cache.get("s", "e", 0) is None
