import threading

import httpx
import pytest

from voiceover.server import make_server


class FakeSession:
    engine_name = "fake-engine"
    duck_ratio = 0.45

    def __init__(self):
        self.calls = []

    def start(self, url, title):
        self.calls.append(("start", url, title))

    def start_with_cues(self, url, title, cues, source):
        self.calls.append(("cues", url, title, cues, source))

    def on_state(self, st, sub_file, enabled):
        self.calls.append(("state", st, sub_file, enabled))
        return True, ["hello"]

    show = None

    def take_sub_to_show(self):
        path, self.show = self.show, None
        return path

    voice = "Hải Đăng"
    push = None

    def take_enabled_push(self):
        v, self.push = self.push, None
        return v

    def set_voice(self, voice):
        self.calls.append(("voice", voice))

    def adjust_offset(self, delta_ms):
        self.calls.append(("offset", delta_ms))
        return "Fake Speakers", 40 + delta_ms

    def stop(self):
        self.calls.append(("stop",))


@pytest.fixture
def server():
    session = FakeSession()
    srv = make_server(session, 0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    with httpx.Client(base_url=base, timeout=5) as client:
        yield client, session
    srv.shutdown()
    srv.server_close()


def test_server_endpoints_roundtrip(server):
    client, session = server
    assert client.get("/health").json() == {"ok": True, "engine": "fake-engine", "duck_ratio": 0.45, "mode": "serve"}

    r = client.post("/session", json={"url": "http://x/a.mkv", "title": None})
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert session.calls[-1] == ("start", "http://x/a.mkv", None)

    body = {"position": 12.5, "paused": False, "speed": 1.5, "sub_delay": -0.25,
            "sub_file": "/tmp/a.srt", "enabled": True}
    assert client.post("/state", json=body).json() == {"speaking": True, "osd": ["hello"], "voice": "Hải Đăng"}
    _, st, sub_file, enabled = session.calls[-1]
    assert (st.position, st.paused, st.speed, st.sub_delay) == (12.5, False, 1.5, -0.25)
    assert sub_file == "/tmp/a.srt" and enabled is True

    assert client.post("/offset", json={"delta_ms": 10}).json() == {"device": "Fake Speakers", "offset_ms": 50}
    assert client.post("/stop").json() == {"ok": True}
    assert session.calls[-1] == ("stop",)


def test_server_bad_requests_return_json_errors(server):
    client, session = server
    r = client.post("/state", content=b"not json")
    assert r.status_code == 400 and r.json()["ok"] is False
    r = client.post("/state", json={"position": 1})
    assert r.status_code == 400 and r.json()["ok"] is False
    assert client.get("/nope").status_code == 404

    def boom(*a):
        raise RuntimeError("kaput")

    session.stop = boom
    r = client.post("/stop")
    assert r.status_code == 500 and r.json()["ok"] is False
    assert client.get("/health").json()["ok"] is True  # server survives


def test_health_includes_duck_ratio_from_config():
    from voiceover.config import Config
    from voiceover.server import _health
    from voiceover.session import Session

    s = Session(Config(duck_ratio=0.5), object(), None, cache=object())
    assert _health(s, {}) == {"ok": True, "engine": "loading", "duck_ratio": 0.5}
    assert _health(None, {}) == {"ok": True, "engine": "loading"}  # session not attached yet


def test_state_returns_sub_add_once(server):
    client, session = server
    session.show = "/tmp/cache/subs/abc.srt"
    body = {"position": 1.0, "paused": False, "speed": 1.0, "sub_delay": 0.0,
            "sub_file": None, "enabled": True}
    assert client.post("/state", json=body).json()["sub_add"] == "/tmp/cache/subs/abc.srt"
    assert "sub_add" not in client.post("/state", json=body).json()


def test_state_passes_voice_to_session(server):
    client, session = server
    body = {"position": 1.0, "paused": False, "speed": 1.0, "sub_delay": 0.0,
            "sub_file": None, "enabled": True, "voice": " Mai Anh "}
    assert client.post("/state", json=body).status_code == 200
    assert ("voice", "Mai Anh") in session.calls
    del body["voice"]
    session.calls.clear()
    client.post("/state", json=body)
    assert not [c for c in session.calls if c[0] == "voice"]


def test_state_reports_voice_and_enabled_push_once(server):
    client, session = server
    body = {"position": 1.0, "paused": False, "speed": 1.0, "sub_delay": 0.0,
            "sub_file": None, "enabled": True}
    session.push = False
    first = client.post("/state", json=body).json()
    assert first["voice"] == "Hải Đăng" and first["enabled"] is False
    assert "enabled" not in client.post("/state", json=body).json()


def test_shutdown_needs_json_content_type(server):
    client, session = server
    r = client.post("/shutdown", content=b"{}", headers={"Content-Type": "text/plain"})
    assert r.status_code == 415


def test_shutdown_with_json_stops_server():
    srv = make_server(FakeSession(), 0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    r = httpx.post(f"http://127.0.0.1:{srv.server_address[1]}/shutdown", json={}, timeout=5)
    assert r.json() == {"ok": True}
    t.join(timeout=5)
    assert not t.is_alive()
    srv.server_close()


def test_session_with_cues_from_browser(server):
    client, session = server
    body = {"url": "https://www.youtube.com/watch?v=abc", "title": "Video", "source": "YouTube: Tiếng Việt",
            "cues": [{"start": 3.0, "end": 4.0, "text": "Hai"}, {"start": 1.0, "end": 2.5, "text": "Một"}]}
    r = client.post("/session", json=body)
    assert r.status_code == 200
    (_, url, title, cues, source), = [c for c in session.calls if c[0] == "cues"]
    assert (url, title, source) == ("https://www.youtube.com/watch?v=abc", "Video", "YouTube: Tiếng Việt")
    assert [(c.index, c.start, c.end, c.text) for c in cues] == [(0, 1.0, 2.5, "Một"), (1, 3.0, 4.0, "Hai")]


@pytest.mark.parametrize("cues", [
    "x", [{"start": "1", "end": 2, "text": "a"}], [{"start": 1, "end": 2}], [{"start": 1, "end": 2, "text": 5}],
])
def test_session_with_bad_cues_is_400(server, cues):
    client, session = server
    r = client.post("/session", json={"url": "u", "cues": cues})
    assert r.status_code == 400
    assert not [c for c in session.calls if c[0] == "cues"]


def test_session_with_cues_needs_json_content_type(server):
    client, session = server
    r = client.post("/session", content=b'{"url":"u","cues":[]}', headers={"Content-Type": "text/plain"})
    assert r.status_code == 415


STATE = {"position": 1.0, "paused": False, "speed": 1.0, "sub_delay": 0.0, "enabled": True}


def test_only_the_session_owner_drives_playback(server):
    client, session = server
    client.post("/session", json={"url": "u", "cues": [], "client": "browser"})
    session.calls.clear()
    r = client.post("/state", json=STATE)  # IINA (no client field) is not the owner
    assert r.json() == {"speaking": False, "osd": [], "inactive": True}
    assert client.post("/stop", json={}).json() == {"ok": True, "inactive": True}
    assert session.calls == []
    r = client.post("/state", json=dict(STATE, client="browser"))
    assert r.json()["speaking"] is True
    assert client.post("/stop", json={"client": "browser"}).json() == {"ok": True}
    assert session.calls[-1] == ("stop",)


def test_new_session_changes_owner(server):
    client, session = server
    client.post("/session", json={"url": "u", "cues": [], "client": "browser"})
    client.post("/session", json={"url": "film"})  # IINA takes it back
    assert client.post("/state", json=STATE).json()["speaking"] is True
    assert client.post("/state", json=dict(STATE, client="browser")).json()["inactive"] is True


def test_cors_only_for_browser_extensions(server):
    client, _ = server
    ext = {"Origin": "moz-extension://1234-abcd"}
    r = client.get("/health", headers=ext)
    assert r.headers["Access-Control-Allow-Origin"] == "moz-extension://1234-abcd"
    pre = client.options("/state", headers={**ext, "Access-Control-Request-Method": "POST",
                                            "Access-Control-Request-Headers": "content-type",
                                            "Access-Control-Request-Private-Network": "true"})
    assert pre.status_code == 204
    assert "POST" in pre.headers["Access-Control-Allow-Methods"]
    assert "content-type" in pre.headers["Access-Control-Allow-Headers"].lower()
    assert pre.headers["Access-Control-Allow-Private-Network"] == "true"
    assert client.get("/health", headers={"Origin": "chrome-extension://x"}).headers["Access-Control-Allow-Origin"] == "chrome-extension://x"
    web = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in web.headers
    assert client.options("/state", headers={"Origin": "https://evil.example"}).status_code == 403
