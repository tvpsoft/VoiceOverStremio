"""Local JSON HTTP API for the IINA plugin (127.0.0.1 only)."""

from __future__ import annotations

import json
import threading
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from voiceover.clock import PlaybackState
from voiceover.subs.parse import Cue

log = logging.getLogger(__name__)

HOST = "127.0.0.1"
MAX_BODY = 1 << 20


class BadRequest(Exception):
    pass


def _num(body: dict[str, Any], key: str) -> float:
    v = body[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise BadRequest(f"{key} must be a number")
    return float(v)


def _bool(body: dict[str, Any], key: str) -> bool:
    v = body[key]
    if not isinstance(v, bool):
        raise BadRequest(f"{key} must be a boolean")
    return v


def _opt_str(body: dict[str, Any], key: str) -> str | None:
    v = body.get(key)
    if v is not None and not isinstance(v, str):
        raise BadRequest(f"{key} must be a string or null")
    return v


class _Handler(BaseHTTPRequestHandler):
    server: "CompanionServer"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - stdlib signature
        log.debug("%s %s", self.address_string(), format % args)

    def _extension_origin(self) -> str | None:
        """Origin of a browser extension (the YouTube extension), else None. Web pages cannot
        claim these origins, so they still get no CORS access."""
        origin = self.headers.get("Origin") or ""
        return origin if origin.startswith(("moz-extension://", "chrome-extension://")) else None

    def _cors(self) -> None:
        origin = self._extension_origin()
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def do_OPTIONS(self) -> None:  # noqa: N802 - CORS preflight (Firefox extensions)
        origin = self._extension_origin()
        self.send_response(204 if origin else 403)
        if origin:
            self._cors()
            self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send(self, code: int, payload: dict[str, Any]) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise BadRequest("body too large")
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            body = json.loads(raw)
        except ValueError as e:
            raise BadRequest(f"invalid JSON: {e}") from e
        if not isinstance(body, dict):
            raise BadRequest("body must be a JSON object")
        return body

    def _is_json(self) -> bool:
        ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        return ctype == "application/json"

    def _dispatch(self, method: str) -> None:
        path = self.path.split("?", 1)[0]
        if method == "POST" and path == "/shutdown":
            self._shutdown()
            return
        if method == "POST" and path == "/session" and not self._is_json():
            # A web page cannot send JSON cross-origin without a preflight (never answered here),
            # so no site can start a session or feed text to be read aloud.
            self._send(415, {"ok": False, "error": "Content-Type must be application/json"})
            return
        try:
            route = self.server.routes.get((method, self.path.split("?", 1)[0]))
            if route is None:
                self._send(404, {"ok": False, "error": "not found"})
                return
            body = self._body() if method == "POST" else {}
            payload = self.server.route_owned(route, path, body)
            if route is _health:
                payload = _health_with_mode(self.server, payload)
            self._send(200, payload)
        except (BadRequest, KeyError, TypeError, ValueError) as e:
            log.warning("bad request %s %s: %r", method, self.path, e)
            self._send(400, {"ok": False, "error": f"bad request: {e!r}"})
        except Exception as e:  # noqa: BLE001 - a handler must never kill the server
            log.exception("error handling %s %s", method, self.path)
            try:
                self._send(500, {"ok": False, "error": str(e)})
            except Exception:  # noqa: BLE001 - client went away
                pass

    def _shutdown(self) -> None:
        # JSON content type only: a web page cannot send it cross-origin without a preflight,
        # which this server never answers, so a browser tab cannot stop the companion.
        if not self._is_json():
            self._send(415, {"ok": False, "error": "Content-Type must be application/json"})
            return
        self._send(200, {"ok": True})
        log.info("shutdown requested")
        threading.Thread(target=self.server.shutdown, name="voiceover-shutdown", daemon=True).start()

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")


def _health(session: Any, body: dict[str, Any]) -> dict[str, Any]:
    if session is None:  # bound before the session is attached (see __main__)
        return {"ok": True, "engine": "loading"}
    return {"ok": True, "engine": session.engine_name, "duck_ratio": session.duck_ratio}


def _health_with_mode(server: "CompanionServer", payload: dict[str, Any]) -> dict[str, Any]:
    payload["mode"] = server.mode
    return payload


MAX_CUES = 20000


def _cues(raw: Any) -> list[Cue]:
    if not isinstance(raw, list) or len(raw) > MAX_CUES:
        raise BadRequest(f"cues must be a list of at most {MAX_CUES}")
    out: list[tuple[float, float, str]] = []
    for c in raw:
        if not isinstance(c, dict):
            raise BadRequest("each cue must be an object")
        start, end, text = _num(c, "start"), _num(c, "end"), c["text"]
        if not isinstance(text, str):
            raise BadRequest("cue text must be a string")
        out.append((start, max(start, end), text))
    out.sort(key=lambda c: c[0])
    return [Cue(i, s, e, t) for i, (s, e, t) in enumerate(out)]


def _session(session: Any, body: dict[str, Any]) -> dict[str, Any]:
    url = body["url"]
    if not isinstance(url, str) or not url:
        raise BadRequest("url must be a non-empty string")
    title = _opt_str(body, "title")
    if "cues" in body:
        session.start_with_cues(url, title, _cues(body["cues"]), _opt_str(body, "source") or "trình duyệt")
    else:
        session.start(url, title)
    return {"ok": True}


def _state(session: Any, body: dict[str, Any]) -> dict[str, Any]:
    st = PlaybackState(
        position=_num(body, "position"),
        paused=_bool(body, "paused"),
        speed=_num(body, "speed"),
        sub_delay=_num(body, "sub_delay"),
    )
    if st.speed <= 0:
        raise BadRequest("speed must be > 0")
    voice = _opt_str(body, "voice")
    set_voice = getattr(session, "set_voice", None)
    if voice is not None and set_voice is not None:
        set_voice(voice.strip())
    speaking, osd = session.on_state(st, _opt_str(body, "sub_file"), _bool(body, "enabled"))
    out: dict[str, Any] = {"speaking": bool(speaking), "osd": list(osd)}
    take = getattr(session, "take_sub_to_show", None)
    path = take() if take is not None else None
    if path:
        out["sub_add"] = path
    # The voice is shared with the menu bar; the player mirrors it into its preferences.
    current = getattr(session, "voice", None)
    if isinstance(current, str) and current:
        out["voice"] = current
    push = getattr(session, "take_enabled_push", None)
    enabled = push() if push is not None else None
    if enabled is not None:
        out["enabled"] = enabled
    return out


def _offset(session: Any, body: dict[str, Any]) -> dict[str, Any]:
    delta = body["delta_ms"]
    if isinstance(delta, bool) or not isinstance(delta, int):
        raise BadRequest("delta_ms must be an integer")
    device, offset = session.adjust_offset(delta)
    return {"device": device, "offset_ms": int(offset)}


def _stop(session: Any, body: dict[str, Any]) -> dict[str, Any]:
    session.stop()
    return {"ok": True}


class CompanionServer(ThreadingHTTPServer):
    daemon_threads = True
    routes = {
        ("GET", "/health"): _health,
        ("POST", "/session"): _session,
        ("POST", "/state"): _state,
        ("POST", "/offset"): _offset,
        ("POST", "/stop"): _stop,
    }

    mode = "serve"  # "menubar" when run by the menu bar app; a second app must not replace it
    owner: str | None = None  # player that opened the current session ("iina", "browser")

    def route_owned(self, route: Any, path: str, body: dict[str, Any]) -> dict[str, Any]:
        """One session, several players (IINA, browser tabs): the player that opened the
        session drives it; reports from the others are ignored until they open their own."""
        client = _opt_str(body, "client") or "iina"  # the IINA plugin predates this field
        if path == "/session":
            payload = route(self.session, body)
            self.owner = client
            return payload
        if path in ("/state", "/stop") and self.owner is not None and client != self.owner:
            if path == "/state":
                return {"speaking": False, "osd": [], "inactive": True}
            return {"ok": True, "inactive": True}
        if path == "/stop":
            self.owner = None
        return route(self.session, body)

    def __init__(self, session: Any, port: int, host: str = HOST) -> None:
        self.session = session  # may be attached after binding (see __main__)
        super().__init__((host, port), _Handler)


def make_server(session: Any, port: int, host: str = HOST) -> CompanionServer:
    """Bind immediately (raises OSError if the port is taken); call serve_forever() to run."""
    return CompanionServer(session, port, host)
