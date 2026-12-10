"""Resolve a playable URL (+ IINA media title) to a release filename."""

from __future__ import annotations

import logging
import re
from urllib.parse import unquote, urlparse

import httpx

log = logging.getLogger(__name__)

TIMEOUT = 5.0
_TORRENT_RE = re.compile(r"^https?://(127\.0\.0\.1|localhost):11470/([0-9a-f]{40})/(\d+)")
_VIDEO_EXTS = {"mkv", "mp4", "avi", "mov", "m4v", "webm", "ts", "wmv"}


def _stats_stream_name(m: re.Match[str], client: httpx.Client) -> str | None:
    host, infohash, idx = m.groups()
    url = f"http://{host}:11470/{infohash}/{idx}/stats.json"
    try:
        resp = client.get(url, timeout=TIMEOUT)
        if resp.status_code != 200:
            log.debug("stats.json status %s", resp.status_code)
            return None
        name = resp.json().get("streamName")
    except (httpx.HTTPError, ValueError, AttributeError) as exc:
        log.debug("stats.json failed: %s", exc)
        return None
    return name if isinstance(name, str) and name else None


def _url_video_name(url: str) -> str | None:
    segment = unquote(urlparse(url).path.rsplit("/", 1)[-1])
    ext = segment.rsplit(".", 1)[-1].lower() if "." in segment else ""
    return segment if ext in _VIDEO_EXTS else None


def resolve_filename(url: str, title: str | None, client: httpx.Client) -> str | None:
    name: str | None = None
    m = _TORRENT_RE.match(url)
    if m:
        name = _stats_stream_name(m, client)
    else:
        name = _url_video_name(url)
    if name:
        return name
    return title if title else None
