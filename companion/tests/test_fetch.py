import json

import httpx
import pytest

from voiceover.subs.fetch import SubEntry, download, list_vietnamese, rank

SUBS_JSON = {
    "subtitles": [
        {
            "id": "7900192",
            "url": "https://subs5.strem.io/en/download/subencoding-stremio-utf8/src-api/file/1956471023",
            "SubEncoding": "UTF-8",
            "lang": "vie",
            "m": "i",
            "g": "68",
            "subtitleFileName": "Collab. Parasite 2019.srt",
            "movieReleaseName": "[Collab] Parasite 2019",
            "releaseGroup": "Collab",
            "season": 0,
            "episode": 0,
        },
        {
            "id": "8010121",
            "url": "https://subs5.strem.io/en/download/subencoding-stremio-utf8/src-api/file/1956579332",
            "lang": "vie",
            "subtitleFileName": "parasite.2019.multi.1080p.bluray.x264-lost.srt",
            "movieReleaseName": "parasite.2019.multi.1080p.bluray.x264-lost",
            "releaseGroup": "lost",
        },
        {
            "id": "8045755",
            "url": "https://subs5.strem.io/en/download/subencoding-stremio-utf8/src-api/file/1956600000",
            "lang": "eng",
        },
    ]
}


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def _json_handler(payload, seen=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(str(request.url))
        return httpx.Response(200, content=json.dumps(payload).encode())

    return handler


def test_filters_vie_only():
    entries = list_vietnamese("movie", "tt0386676", _client(_json_handler(SUBS_JSON)))
    assert [e.id for e in entries] == ["7900192", "8010121"]
    assert entries[0] == SubEntry(
        id="7900192",
        url=SUBS_JSON["subtitles"][0]["url"],
        release_name="[Collab] Parasite 2019",
        file_name="Collab. Parasite 2019.srt",
    )
    assert entries[1].release_name == "parasite.2019.multi.1080p.bluray.x264-lost"
    assert entries[1].file_name == "parasite.2019.multi.1080p.bluray.x264-lost.srt"


def test_missing_names_default_to_empty():
    entries = list_vietnamese("movie", "tt0386676", _client(_json_handler(
        {"subtitles": [{"id": 5, "url": "https://x/5", "lang": "vie"}]}
    )))
    assert entries == [SubEntry(id="5", url="https://x/5", release_name="", file_name="")]


def test_rank_prefers_release_match():
    entries = list_vietnamese("movie", "tt0386676", _client(_json_handler(SUBS_JSON)))
    ranked = rank(entries, "Parasite.2019.720p.BluRay.x264-REGRET.mkv")
    assert ranked[0].id == "8010121"


def test_rank_stable_when_tie():
    a = SubEntry(id="a", url="u", release_name="Foo Bar", file_name="")
    b = SubEntry(id="b", url="u", release_name="Foo Bar", file_name="")
    c = SubEntry(id="c", url="u", release_name="Foo Bar", file_name="")
    assert [e.id for e in rank([a, b, c], "Foo.Bar.mkv")] == ["a", "b", "c"]


def test_rank_release_group_is_case_insensitive():
    matching = SubEntry(id="m", url="u", release_name="Other.Name-regret", file_name="")
    other = SubEntry(id="o", url="u", release_name="Parasite.2019.720p.BluRay.x264", file_name="")
    ranked = rank([other, matching], "Parasite.2019.720p.BluRay.x264-REGRET.mkv")
    assert ranked[0].id == "m"


def test_series_url_format():
    seen: list[str] = []
    list_vietnamese("series", "tt0386676:2:3", _client(_json_handler({"subtitles": []}, seen)))
    assert seen == ["https://opensubtitles-v3.strem.io/subtitles/series/tt0386676:2:3.json"]


def test_list_returns_empty_on_network_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    assert list_vietnamese("movie", "tt0386676", _client(handler)) == []


def test_list_returns_empty_on_non_200_or_bad_json():
    assert list_vietnamese("movie", "tt1", _client(lambda r: httpx.Response(500))) == []
    bad = _client(lambda r: httpx.Response(200, content=b"<html>not json"))
    assert list_vietnamese("movie", "tt1", bad) == []


def test_download_returns_bytes():
    entry = SubEntry(id="1", url="https://subs5.strem.io/file/1", release_name="", file_name="")
    client = _client(lambda r: httpx.Response(200, content="1\n00:00:01,000 --> 00:00:02,000\nXin chào\n".encode()))
    assert download(entry, client).startswith(b"1\n00:00:01,000")


def test_download_raises_on_http_error():
    entry = SubEntry(id="1", url="https://subs5.strem.io/file/1", release_name="", file_name="")
    client = _client(lambda r: httpx.Response(404))
    with pytest.raises(httpx.HTTPError):
        download(entry, client)
