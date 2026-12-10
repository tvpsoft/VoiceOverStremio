"""Parse srt/vtt/ass subtitle bytes into Cue objects."""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass

import pysubs2
from charset_normalizer import from_bytes


@dataclass(frozen=True)
class Cue:
    index: int
    start: float  # seconds
    end: float  # seconds
    text: str


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    match = from_bytes(data, cp_isolation=["cp1258", "cp1252"]).best()
    if match is None:
        match = from_bytes(data).best()
    if match is not None:
        return str(match)
    return data.decode("cp1258", errors="replace")


def _format_from_hint(filename_hint: str) -> str | None:
    ext = filename_hint.rsplit(".", 1)[-1].lower() if "." in filename_hint else ""
    return {"srt": "srt", "vtt": "vtt", "ass": "ass", "ssa": "ass"}.get(ext)


def parse_subtitles(data: bytes, filename_hint: str = "") -> list[Cue]:
    text = unicodedata.normalize("NFC", _decode(data))
    try:
        subs = pysubs2.SSAFile.from_string(text)  # detect format from content
    except Exception:
        fmt = _format_from_hint(filename_hint)
        if fmt is None:
            raise
        subs = pysubs2.SSAFile.from_string(text, format_=fmt)
    events = sorted(
        (e for e in subs.events if not e.is_comment), key=lambda e: e.start
    )
    return [
        Cue(i, e.start / 1000.0, e.end / 1000.0, e.text.replace("\\N", "\n").replace("\\n", "\n"))
        for i, e in enumerate(events)
    ]
