"""Clean subtitle cue text for speech; None means do not read."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import replace

from .parse import Cue

_TAGS = re.compile(r"\{[^}]*\}|<[^>]*>")
_ANNOT = re.compile(r"\[[^\]]*\]|\([^)]*\)")
_CREDIT = re.compile(
    r"^(?:(?:phụ đề|phu de|dịch|biên dịch|người dịch|phim|timing|encode)\s*:"
    r"|(?:translator|reviewer|transcriber)\s*:"
    r"|(?:sub(?:bed)? by|translated by)\b)",
    re.IGNORECASE,
)
_SPEAKER = re.compile(r"^([^\W\d_]+(?: [^\W\d_]+){0,2})\s*:\s*(\S.*)$")
_MUSIC = "♪♫♬"


def _clean_line(line: str) -> str | None:
    line = line.strip()
    if any(c in line for c in _MUSIC):
        return None
    line = _ANNOT.sub(" ", line).strip()
    line = re.sub(r"^-+\s*", "", line)
    if _CREDIT.match(line):
        return None
    m = _SPEAKER.match(line)
    if m and m.group(1).isupper():
        line = m.group(2)
    line = re.sub(r"\s+", " ", line).strip()
    if not any(c.isalnum() for c in line):
        return None
    return line


def clean_text(text: str) -> str | None:
    text = _TAGS.sub("", unicodedata.normalize("NFC", text))
    lines = (_clean_line(raw) for raw in text.splitlines())
    kept = [ln for ln in lines if ln]
    return " ".join(kept) if kept else None


def clean_cues(cues: list[Cue]) -> list[Cue]:
    out: list[Cue] = []
    for cue in cues:
        cleaned = clean_text(cue.text)
        if cleaned is not None:
            out.append(replace(cue, index=len(out), text=cleaned))
    return out
