import httpx

from voiceover.identify.filename import resolve_filename
from voiceover.identify.media import MediaGuess, guess_media, lookup_stremio_id

HASH = "7707bb71dc1231f5c4a78d78d4c2490b9b99b551"


def make_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_resolve_stremio_torrent_uses_stream_name():
    name = "Resident.Alien.S01E04.1080p.BluRay.x265-RARBG[eztv.re].mp4"

    def handler(request):
        assert request.url.path == f"/{HASH}/2/stats.json"
        return httpx.Response(
            200, json={"streamName": name, "name": "Resident.Alien.S01.1080p"}
        )

    with make_client(handler) as c:
        got = resolve_filename(f"http://127.0.0.1:11470/{HASH}/2", None, c)
    assert got == name


def test_resolve_http_url_last_segment():
    def handler(request):
        raise AssertionError("no network expected")

    with make_client(handler) as c:
        got = resolve_filename(
            "https://x/dl/The%20Office.S02E03.1080p.mkv?token=a", None, c
        )
    assert got == "The Office.S02E03.1080p.mkv"


def test_resolve_falls_back_to_title():
    def handler(request):
        return httpx.Response(500)

    with make_client(handler) as c:
        assert (
            resolve_filename(f"http://127.0.0.1:11470/{HASH}/2", "My Title", c)
            == "My Title"
        )
        assert resolve_filename("https://x/stream/abc", "My Title", c) == "My Title"
        assert resolve_filename("https://x/stream/abc", "", c) is None


def test_guess_series():
    g = guess_media("The.Office.S02E03.1080p.BluRay.x264.mkv")
    assert g == MediaGuess("series", "The Office", None, 2, 3)


def test_guess_movie_year():
    g = guess_media("Parasite.2019.720p.BluRay.x264.mkv")
    assert g is not None
    assert (g.kind, g.title, g.year) == ("movie", "Parasite", 2019)


def _cinemeta(handler_log=None):
    metas = [
        {"id": "tt0290978", "name": "The Office", "releaseInfo": "2001", "type": "series"},
        {"id": "tt0386676", "name": "The Office", "releaseInfo": "2005-2013", "type": "series"},
    ]

    def handler(request):
        if handler_log is not None:
            handler_log.append(str(request.url))
        return httpx.Response(200, json={"metas": metas})

    return handler


def test_lookup_prefers_year_match():
    log = []
    with make_client(_cinemeta(log)) as c:
        no_year = MediaGuess("series", "The Office", None, 2, 3)
        assert lookup_stremio_id(no_year, c) == "tt0290978:2:3"
        with_year = MediaGuess("series", "The Office", 2005, 2, 3)
        assert lookup_stremio_id(with_year, c) == "tt0386676:2:3"
    assert "/catalog/series/top/search=The%20Office.json" in log[0]


def test_lookup_movie_returns_bare_id():
    with make_client(_cinemeta()) as c:
        assert lookup_stremio_id(MediaGuess("movie", "The Office", 2001, None, None), c) == "tt0290978"


def test_lookup_none_when_no_results():
    with make_client(lambda r: httpx.Response(200, json={"metas": []})) as c:
        assert lookup_stremio_id(MediaGuess("movie", "Zzz", None, None, None), c) is None


def test_lookup_none_on_error():
    with make_client(lambda r: httpx.Response(503)) as c:
        assert lookup_stremio_id(MediaGuess("movie", "Zzz", None, None, None), c) is None

    def boom(request):
        raise httpx.ConnectError("down")

    with make_client(boom) as c:
        assert lookup_stremio_id(MediaGuess("movie", "Zzz", None, None, None), c) is None
