import plistlib
from pathlib import Path

from voiceover import menubar


def test_agent_program_prefers_app():
    assert menubar.agent_program(Path("/Applications/V.app"), "/x/voiceover-companion") == [
        "/usr/bin/open", "-g", "-a", "/Applications/V.app"]
    assert menubar.agent_program(None, "/x/voiceover-companion") == ["/x/voiceover-companion", "menubar"]


def test_write_login_item(tmp_path):
    p = tmp_path / "LaunchAgents" / "a.plist"
    menubar.write_login_item(p, ["/usr/bin/open", "-a", "X"])
    with p.open("rb") as f:
        d = plistlib.load(f)
    assert d["Label"] == menubar.AGENT_LABEL and d["RunAtLoad"] is True
    assert d["ProgramArguments"] == ["/usr/bin/open", "-a", "X"]


def test_icon_state():
    ready = {"engine_ready": True, "playing": True, "enabled": True}
    assert menubar.icon_state({}, False, None) == "loading"
    assert menubar.icon_state(ready, False, None) == "idle"
    assert menubar.icon_state(ready, True, None) == "speaking"
    assert menubar.icon_state({**ready, "enabled": False}, False, None) == "off"
    assert menubar.icon_state(ready, True, "boom") == "error"
    assert set(menubar.ICONS) == {"loading", "idle", "speaking", "off", "error"}


def test_lines():
    st = {"engine_ready": True, "voice": "Mai Anh", "playing": True, "film": "Resident.Alien.S01E03"}
    assert menubar.status_line(st, "Galaxy Buds3", None) == "● Đang chạy · Mai Anh · Galaxy Buds3"
    assert menubar.status_line({}, "", None) == "⏳ Đang nạp giọng đọc…"
    assert menubar.status_line(st, "", "Cổng bận").startswith("⚠️")
    assert menubar.film_line(st) == "Phim: Resident.Alien.S01E03"
    assert menubar.film_line({**st, "playing": False}) == "Chưa phát phim"
    assert menubar.film_line({**st, "film": "x" * 60}).endswith("…")


def test_config_env_override(tmp_path, monkeypatch):
    from voiceover.config import load_config, save_config_value
    p = tmp_path / "alt.toml"
    monkeypatch.setenv("VOICEOVER_STREMIO_CONFIG", str(p))
    save_config_value(None, "port", 47999)
    assert load_config().port == 47999
