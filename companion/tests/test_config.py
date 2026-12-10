from pathlib import Path

from voiceover.config import Config, load_config, save_device_offset


def test_defaults_when_file_missing(tmp_path: Path):
    p = tmp_path / "missing.toml"
    assert load_config(p) == Config()


def test_partial_toml_overrides(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text("duck_ratio = 0.5\n", encoding="utf-8")
    cfg = load_config(p)
    assert cfg.duck_ratio == 0.5
    assert cfg.voice == "Hải Đăng"
    assert cfg.tts_model == "v3turbo"
    assert cfg.max_speedup == 1.3
    assert cfg.port == 47811


def test_save_device_offset_roundtrip(tmp_path: Path):
    p = tmp_path / "sub" / "config.toml"
    save_device_offset(p, "AirPods Pro", 180)
    assert load_config(p).device_offsets_ms == {"AirPods Pro": 180}


def test_save_device_offset_preserves_other_keys(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text('duck_ratio = 0.5\nvoice = "Hải Đăng"\n', encoding="utf-8")
    save_device_offset(p, "AirPods Pro", 180)
    save_device_offset(p, "MacBook Speakers", -40)
    cfg = load_config(p)
    assert cfg.duck_ratio == 0.5
    assert cfg.voice == "Hải Đăng"
    assert cfg.device_offsets_ms == {"AirPods Pro": 180, "MacBook Speakers": -40}


def test_unknown_key_ignored(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text("bogus_key = 1\nport = 5000\n", encoding="utf-8")
    cfg = load_config(p)
    assert cfg.port == 5000
    assert not hasattr(cfg, "bogus_key")


def test_save_config_value_keeps_other_keys(tmp_path):
    from voiceover.config import save_config_value, save_device_offset
    p = tmp_path / "c.toml"
    save_device_offset(p, "AirPods", 120)
    save_config_value(p, "voice", "Mai Anh")
    cfg = load_config(p)
    assert cfg.voice == "Mai Anh" and cfg.device_offsets_ms == {"AirPods": 120}
