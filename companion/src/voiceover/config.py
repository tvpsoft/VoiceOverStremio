"""User configuration loaded from ~/.config/voiceover-stremio/config.toml."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover - Python 3.10 fallback, not exercised (pinned to 3.12)
    import tomli as tomllib

DEFAULT_PATH = Path("~/.config/voiceover-stremio/config.toml").expanduser()


@dataclass
class Config:
    voice: str = "Hải Đăng"
    tts_model: str = "v3turbo"  # từ Task 0 ("v3turbo" | "v3nano")
    duck_ratio: float = 0.30
    max_speedup: float = 1.3
    max_lag_s: float = 2.0
    lookahead_s: float = 90.0
    port: int = 47811
    device_offsets_ms: dict[str, int] = field(default_factory=dict)
    cache_dir: Path = Path("~/Library/Caches/VoiceOverStremio").expanduser()


def _resolve(path: Path | None) -> Path:
    if path is not None:
        return path
    env = os.environ.get("VOICEOVER_STREMIO_CONFIG")  # another config file (testing, second setup)
    return Path(env).expanduser() if env else DEFAULT_PATH


def _read_raw(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("rb") as f:
        return tomllib.load(f)


def load_config(path: Path | None = None) -> Config:
    """Load config; missing file yields defaults, unknown keys are ignored."""
    raw = _read_raw(_resolve(path))
    known = {f.name for f in fields(Config)}
    values: dict[str, Any] = {k: v for k, v in raw.items() if k in known}
    if "cache_dir" in values:
        values["cache_dir"] = Path(values["cache_dir"]).expanduser()
    if "device_offsets_ms" in values:
        values["device_offsets_ms"] = {str(k): int(v) for k, v in values["device_offsets_ms"].items()}
    return Config(**values)


def _toml_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        # JSON string escaping is valid TOML basic-string escaping.
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        return repr(value)
    raise TypeError(f"unsupported config value: {value!r}")


def _dump(raw: dict[str, Any]) -> str:
    lines: list[str] = []
    tables: dict[str, dict[str, Any]] = {}
    for key, value in raw.items():
        if isinstance(value, dict):
            tables[key] = value
        else:
            lines.append(f"{key} = {_toml_scalar(value)}")
    for name, table in tables.items():
        lines.append("")
        lines.append(f"[{name}]")
        for k, v in table.items():
            lines.append(f"{json.dumps(str(k), ensure_ascii=False)} = {_toml_scalar(v)}")
    return "\n".join(lines) + "\n"


def save_device_offset(path: Path | None, device: str, offset_ms: int) -> None:
    """Set one device's audio offset, preserving every other key in the file."""
    target = _resolve(path)
    raw = _read_raw(target)
    table = dict(raw.get("device_offsets_ms", {}))
    table[device] = int(offset_ms)
    raw["device_offsets_ms"] = table
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_dump(raw), encoding="utf-8")


def save_config_value(path: Path | None, key: str, value: Any) -> None:
    """Set one top-level key, preserving every other key in the file."""
    target = _resolve(path)
    raw = _read_raw(target)
    raw[key] = value
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_dump(raw), encoding="utf-8")
