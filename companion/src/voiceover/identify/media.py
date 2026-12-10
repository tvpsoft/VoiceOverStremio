"""Guess media from a filename and look it up on Cinemeta."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Literal
from urllib.parse import quote

import httpx
from guessit import guessit

log = logging.getLogger(__name__)

TIMEOUT = 5.0
CINEMETA = "https://v3-cinemeta.strem.io"


@dataclass(frozen=True)
class MediaGuess:
    kind: Literal["movie", "series"]
    title: str
    year: int | None
    season: int | None
    episode: int | None


def guess_media(filename: str) -> MediaGuess | None:
    info = guessit(filename)
    title = info.get("title")
    if not title:
        return None
    year = info.get("year")
    if info.get("type") == "episode":
        season, episode = info.get("season"), info.get("episode")
        if isinstance(episode, list):
            episode = episode[0]
        return MediaGuess("series", str(title), year, season, episode)
    return MediaGuess("movie", str(title), year, None, None)


def lookup_stremio_id(guess: MediaGuess, client: httpx.Client) -> str | None:
    url = f"{CINEMETA}/catalog/{guess.kind}/top/search={quote(guess.title)}.json"
    try:
        resp = client.get(url, timeout=TIMEOUT)
        if resp.status_code != 200:
            log.debug("cinemeta status %s", resp.status_code)
            return None
        metas = resp.json().get("metas") or []
    except (httpx.HTTPError, ValueError, AttributeError) as exc:
        log.debug("cinemeta failed: %s", exc)
        return None
    if not metas:
        return None
    chosen = metas[0]
    if guess.year is not None:
        for meta in metas:
            if str(meta.get("releaseInfo", "")).startswith(str(guess.year)):
                chosen = meta
                break
    imdb_id = chosen.get("id")
    if not imdb_id:
        return None
    if guess.kind == "series" and guess.season is not None and guess.episode is not None:
        return f"{imdb_id}:{guess.season}:{guess.episode}"
    return imdb_id
