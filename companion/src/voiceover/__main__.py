"""Entry point: ``voiceover-companion serve`` (console) or ``menubar`` (menu bar app)."""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
from typing import Any

import httpx

from voiceover.config import Config, load_config, save_config_value

log = logging.getLogger("voiceover")

HTTP_TIMEOUT_S = 10.0
TAKEOVER_WAIT_S = 5.0


def _health(port: int) -> dict[str, Any] | None:
    try:
        r = httpx.get(f"http://127.0.0.1:{port}/health", timeout=2.0)
        data = r.json()
        return data if r.status_code == 200 and data.get("ok") is True else None
    except Exception:  # noqa: BLE001 - anything else on the port is "not a companion"
        return None


def _companion_running(port: int) -> bool:
    return _health(port) is not None


def _load_config() -> Config:
    try:
        return load_config()
    except Exception as e:  # noqa: BLE001 - malformed config must not stop playback
        log.error("cannot read config (%s); using defaults", e)
        return Config()


class PortBusy(Exception):
    """The port is held: ``companion`` says whether by another companion (and its mode)."""

    def __init__(self, message: str, companion: dict[str, Any] | None) -> None:
        super().__init__(message)
        self.companion = companion


class Companion:
    """Server + session + voice output, running the HTTP server on a background thread."""

    def __init__(self, cfg: Config, *, mode: str = "serve", takeover: bool = False) -> None:
        from voiceover.audio_out import VoiceOutput
        from voiceover.server import make_server
        from voiceover.session import Session

        self.cfg = cfg
        self.load_error: str | None = None
        self.server = self._bind(make_server, cfg.port, takeover)  # /health must answer during engine load
        self.server.mode = mode
        self.output = VoiceOutput(cfg)
        self.client = httpx.Client(follow_redirects=True, timeout=HTTP_TIMEOUT_S)
        self.session = Session(
            cfg, self.output, self.client, save_voice=lambda v: save_config_value(None, "voice", v)
        )
        self.server.session = self.session
        self._thread: threading.Thread | None = None

    @staticmethod
    def _bind(make_server: Any, port: int, takeover: bool) -> Any:
        try:
            return make_server(None, port)
        except OSError as e:
            other = _health(port)
            # Replace a console/plugin-started companion, never another menu bar app.
            if not (takeover and other is not None and other.get("mode") != "menubar"):
                raise PortBusy(str(e), other) from e
        log.info("replacing the companion already on port %d", port)
        try:
            httpx.post(f"http://127.0.0.1:{port}/shutdown", json={}, timeout=2.0)
        except Exception:  # noqa: BLE001 - it may close the connection while exiting
            pass
        deadline = time.monotonic() + TAKEOVER_WAIT_S
        while True:
            try:
                return make_server(None, port)
            except OSError as e:
                if time.monotonic() > deadline:
                    raise PortBusy(str(e), _health(port)) from e
                time.sleep(0.2)

    def start(self) -> None:
        from voiceover.tts.engine import make_engine

        def load_engine() -> None:
            try:
                self.session.set_engine(make_engine(self.cfg))
                log.info("TTS engine ready: %s", self.session.engine_name)
            except Exception as e:  # noqa: BLE001
                self.load_error = str(e) or type(e).__name__
                log.exception("TTS engine failed to load")

        threading.Thread(target=load_engine, name="voiceover-engine-load", daemon=True).start()
        self.session.start_loop()
        self._thread = threading.Thread(target=self.server.serve_forever, name="voiceover-http", daemon=True)
        self._thread.start()
        log.info("listening on 127.0.0.1:%d", self.cfg.port)

    def wait(self) -> None:
        """Block until the server stops (Ctrl+C or POST /shutdown)."""
        while self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=0.5)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def close(self) -> None:
        if self.running:
            self.server.shutdown()
        self.server.server_close()
        self.session.close()
        self.output.close()
        self.client.close()


def serve() -> int:
    cfg = _load_config()
    try:
        companion = Companion(cfg)
    except PortBusy as e:
        if e.companion is not None:
            log.info("another companion already serves port %d; exiting", cfg.port)
            return 0
        print(f"voiceover-companion: port {cfg.port} is in use by another program ({e})", file=sys.stderr)
        return 1
    companion.start()
    try:
        companion.wait()
    except KeyboardInterrupt:
        pass
    finally:
        companion.close()
    return 0


def _quiet_third_party(verbose: bool) -> None:
    if not verbose:
        return
    # -v is for our own debug lines; these libraries flood the log at DEBUG.
    for name in ("httpx", "httpx2", "httpcore", "httpcore2", "rebulk", "urllib3", "filelock", "asyncio"):
        logging.getLogger(name).setLevel(logging.INFO)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voiceover-companion")
    parser.add_argument(
        "command",
        choices=["serve", "menubar"],
        help="serve: run in this terminal; menubar: run with a menu bar icon",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    args = parser.parse_args(argv)
    if args.command == "menubar":
        from voiceover.menubar import run_menubar

        return run_menubar(verbose=args.verbose)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    _quiet_third_party(args.verbose)
    return serve()


if __name__ == "__main__":
    sys.exit(main())
