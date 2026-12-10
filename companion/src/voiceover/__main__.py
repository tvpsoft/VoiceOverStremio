"""Entry point: ``voiceover-companion serve``."""

from __future__ import annotations

import argparse
import logging
import sys
import threading

import httpx

from voiceover.config import Config, load_config

log = logging.getLogger("voiceover")

HTTP_TIMEOUT_S = 10.0


def _companion_running(port: int) -> bool:
    try:
        r = httpx.get(f"http://127.0.0.1:{port}/health", timeout=2.0)
        return r.status_code == 200 and r.json().get("ok") is True
    except Exception:  # noqa: BLE001 - anything else on the port is "not a companion"
        return False


def _load_config() -> Config:
    try:
        return load_config()
    except Exception as e:  # noqa: BLE001 - malformed config must not stop playback
        log.error("cannot read config (%s); using defaults", e)
        return Config()


def serve() -> int:
    from voiceover.audio_out import VoiceOutput
    from voiceover.server import make_server
    from voiceover.session import Session
    from voiceover.tts.engine import make_engine

    cfg = _load_config()
    try:
        server = make_server(None, cfg.port)  # bind first: /health must answer during engine load
    except OSError as e:
        if _companion_running(cfg.port):
            log.info("another companion already serves port %d; exiting", cfg.port)
            return 0
        print(f"voiceover-companion: port {cfg.port} is in use by another program ({e})", file=sys.stderr)
        return 1

    output = VoiceOutput(cfg)
    client = httpx.Client(follow_redirects=True, timeout=HTTP_TIMEOUT_S)
    session = Session(cfg, output, client)
    server.session = session

    def load_engine() -> None:
        try:
            session.set_engine(make_engine(cfg))
            log.info("TTS engine ready: %s", session.engine_name)
        except Exception:  # noqa: BLE001
            log.exception("TTS engine failed to load")

    threading.Thread(target=load_engine, name="voiceover-engine-load", daemon=True).start()
    session.start_loop()
    log.info("listening on 127.0.0.1:%d", cfg.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        session.close()
        output.close()
        client.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voiceover-companion")
    parser.add_argument("command", choices=["serve"], help="run the local companion server")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if args.command == "serve":
        return serve()
    return 2


if __name__ == "__main__":
    sys.exit(main())
