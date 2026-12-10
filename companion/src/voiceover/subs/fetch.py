"""Find, rank and download Vietnamese subtitles from Stremio's OpenSubtitles v3 addon."""
from __future__ import annotations

import re
from dataclasses import dataclass

import httpx

BASE_URL = "https://opensubtitles-v3.strem.io"
LANG = "vie"
_SPLIT = re.compile(r"[.\-_\s\[\]()]+")
_EXTENSIONS = {"srt", "vtt", "ass", "ssa", "sub", "mkv", "mp4", "avi", "m4v", "mov", "webm", "ts"}


@dataclass(frozen=True)
class SubEntry:
    id: str
    url: str
    release_name: str
    file_name: str


def _strip_ext(name: str) -> str:
    stem, dot, ext = name.rpartition(".")
    if dot and ext.lower() in _EXTENSIONS:
        return stem
    return name


def _tokens(name: str) -> set[str]:
    return {t for t in _SPLIT.split(_strip_ext(name).lower()) if t}


def _group(name: str) -> str | None:
    stem = _strip_ext(name)
    if "-" not in stem:
        return None
    group = stem.rsplit("-", 1)[1].strip().lower()
    return group or None


def _entry_group(entry: SubEntry) -> str | None:
    return _group(entry.release_name) or _group(entry.file_name)


def list_vietnamese(kind: str, stremio_id: str, client: httpx.Client) -> list[SubEntry]:
    """Return Vietnamese subtitle entries; any failure yields an empty list."""
    try:
        response = client.get(f"{BASE_URL}/subtitles/{kind}/{stremio_id}.json")
        if response.status_code != 200:
            return []
        subtitles = response.json().get("subtitles")
    except (httpx.HTTPError, ValueError, AttributeError):
        return []
    if not isinstance(subtitles, list):
        return []
    entries: list[SubEntry] = []
    for item in subtitles:
        if not isinstance(item, dict) or item.get("lang") != LANG or not item.get("url"):
            continue
        entries.append(
            SubEntry(
                id=str(item.get("id", "")),
                url=item["url"],
                release_name=item.get("movieReleaseName") or "",
                file_name=item.get("subtitleFileName") or "",
            )
        )
    return entries


def rank(entries: list[SubEntry], video_filename: str) -> list[SubEntry]:
    """Sort best match first (Jaccard on name tokens, +1 for matching release group)."""
    video_tokens = _tokens(video_filename)
    video_group = _group(video_filename)

    def score(entry: SubEntry) -> float:
        tokens = _tokens(entry.release_name) | _tokens(entry.file_name)
        union = tokens | video_tokens
        value = len(tokens & video_tokens) / len(union) if union else 0.0
        group = _entry_group(entry)
        if video_group is not None and group == video_group:
            value += 1.0
        return value

    return sorted(entries, key=score, reverse=True)


def download(entry: SubEntry, client: httpx.Client) -> bytes:
    """Return subtitle bytes; raises httpx.HTTPError on failure."""
    response = client.get(entry.url)
    response.raise_for_status()
    return response.content
