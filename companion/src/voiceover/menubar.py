"""Menu bar app: runs the companion in the background with a status icon and menu."""

from __future__ import annotations

import logging
import logging.handlers
import os
import plistlib
import subprocess
import sys
from pathlib import Path
from typing import Any

log = logging.getLogger("voiceover.menubar")

APP_NAME = "VoiceOver Stremio"
AGENT_LABEL = "com.tvpsoft.voiceover-stremio"
LOG_PATH = Path("~/Library/Logs/VoiceOverStremio/companion.log").expanduser()
AGENT_PATH = Path(f"~/Library/LaunchAgents/{AGENT_LABEL}.plist").expanduser()
APP_PATHS = (Path(f"/Applications/{APP_NAME}.app"), Path(f"~/Applications/{APP_NAME}.app").expanduser())

# SF Symbols for the status icon, by state.
ICONS = {
    "loading": "hourglass",
    "idle": "waveform",
    "speaking": "waveform.circle.fill",
    "off": "speaker.slash",
    "error": "exclamationmark.triangle",
}


# -- pure helpers (unit-tested) ------------------------------------------
def installed_app() -> Path | None:
    for p in APP_PATHS:
        if p.exists():
            return p
    return None


def agent_program(app: Path | None, executable: str) -> list[str]:
    """Login item command: the .app when installed (keeps its name), else the CLI."""
    if app is not None:
        return ["/usr/bin/open", "-g", "-a", str(app)]
    return [executable, "menubar"]


def write_login_item(path: Path, program: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        plistlib.dump(
            {"Label": AGENT_LABEL, "ProgramArguments": program, "RunAtLoad": True, "ProcessType": "Interactive"},
            f,
        )


def icon_state(status: dict[str, Any], speaking: bool, error: str | None) -> str:
    if error:
        return "error"
    if not status.get("engine_ready"):
        return "loading"
    if status.get("playing") and status.get("enabled") is False:
        return "off"
    return "speaking" if speaking else "idle"


def status_line(status: dict[str, Any], device: str, error: str | None) -> str:
    if error:
        return f"⚠️ {error}"
    if not status.get("engine_ready"):
        return "⏳ Đang nạp giọng đọc…"
    return f"● Đang chạy · {status.get('voice')} · {device}"


def film_line(status: dict[str, Any]) -> str:
    film = status.get("film")
    if not status.get("playing"):
        return "Chưa phát phim"
    if not film:
        return "Đang phát"
    return f"Phim: {film if len(film) <= 48 else film[:47] + '…'}"


def setup_logging(verbose: bool) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(LOG_PATH, maxBytes=2_000_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    if sys.stderr is not None and sys.stderr.isatty():
        root.addHandler(logging.StreamHandler())
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    from voiceover.__main__ import _quiet_third_party

    _quiet_third_party(verbose)


# -- the app ---------------------------------------------------------------
def run_menubar(verbose: bool = False) -> int:
    import rumps
    from AppKit import NSApplication, NSImage

    from voiceover.__main__ import Companion, PortBusy, _load_config

    setup_logging(verbose)
    # No Dock icon: set before rumps creates its run loop (the .app's LSUIElement does not
    # reach the Python process it execs).
    NSApplication.sharedApplication().setActivationPolicy_(1)  # Accessory

    from Foundation import NSBundle

    log.info("menu bar app starting (bundle %s)", NSBundle.mainBundle().bundleIdentifier())
    cfg = _load_config()
    companion: Companion | None = None
    error: str | None = None
    try:
        companion = Companion(cfg, mode="menubar", takeover=True)
        companion.start()
    except PortBusy as e:
        if e.companion is not None and e.companion.get("mode") == "menubar":
            log.info("menu bar app already running; exiting")
            return 0
        error = f"Cổng {cfg.port} đang bị chương trình khác dùng"
        log.error("port %d busy: %s", cfg.port, e)

    class App(rumps.App):
        def __init__(self) -> None:
            super().__init__(APP_NAME, title="🎙", quit_button=None)
            self.status_item = rumps.MenuItem("")
            self.film_item = rumps.MenuItem("")
            self.enabled_item = rumps.MenuItem("Thuyết minh bật", callback=self.toggle_enabled)
            self.voice_menu = rumps.MenuItem("Giọng đọc")
            self.login_item = rumps.MenuItem("Mở cùng máy Mac", callback=self.toggle_login)
            self.menu = [
                self.status_item,
                self.film_item,
                None,
                self.enabled_item,
                self.voice_menu,
                None,
                self.login_item,
                rumps.MenuItem("Mở nhật ký", callback=self.open_log),
                rumps.MenuItem("Khởi động lại", callback=self.restart),
                rumps.MenuItem("Thoát", callback=self.quit),
            ]
            self._voices_shown: list[str] = []
            self._icon: str | None = None
            self.timer = rumps.Timer(self.refresh, 1)
            self.timer.start()

        # -- refresh (main thread, every second) --
        def refresh(self, _sender: Any = None) -> None:
            try:
                self._refresh()
            except Exception:  # noqa: BLE001 - a UI glitch must not stop the companion
                log.exception("menu refresh failed")

        def _refresh(self) -> None:
            err = error
            if companion is not None and not err:
                if companion.load_error:
                    err = "Không nạp được giọng đọc"
                elif not companion.running:
                    err = "Chương trình phụ đã dừng"
            status = companion.session.status() if companion is not None else {}
            device = companion.output.device_name() if companion is not None else ""
            speaking = companion is not None and companion.output.busy_remaining() > 0
            self.status_item.title = status_line(status, device, err)
            self.film_item.title = film_line(status)
            playing = bool(status.get("playing"))
            self.enabled_item.state = 1 if status.get("enabled", True) is not False else 0
            self.enabled_item.set_callback(self.toggle_enabled if playing else None)
            self._sync_voices(status.get("voice"))
            self.login_item.state = 1 if AGENT_PATH.exists() else 0
            self._set_icon(icon_state(status, speaking, err))

        def _set_icon(self, state: str) -> None:
            if state == self._icon:
                return
            button = getattr(getattr(self, "_nsapp", None), "nsstatusitem", None)
            if button is None:
                return
            img = NSImage.imageWithSystemSymbolName_accessibilityDescription_(ICONS[state], APP_NAME)
            if img is None:
                button.setTitle_("🎙")
            else:
                img.setTemplate_(True)
                button.setImage_(img)
                button.setTitle_("")
            self._icon = state

        def _sync_voices(self, current: str | None) -> None:
            voices = companion.session.voices() if companion is not None else []
            names = [name for _, name in voices]
            if names != self._voices_shown:
                if self.voice_menu._menu is not None:
                    self.voice_menu.clear()
                for label, name in voices:
                    item = rumps.MenuItem(label, callback=self.pick_voice)
                    item.voice_name = name
                    self.voice_menu.add(item)
                self._voices_shown = names
            for item in self.voice_menu.values():
                item.state = 1 if getattr(item, "voice_name", None) == current else 0

        # -- actions --
        def toggle_enabled(self, sender: Any) -> None:
            if companion is not None:
                companion.session.request_enabled(not bool(sender.state))
                sender.state = 0 if sender.state else 1

        def pick_voice(self, sender: Any) -> None:
            if companion is not None:
                companion.session.set_voice(sender.voice_name)
                self.refresh()

        def toggle_login(self, sender: Any) -> None:
            try:
                if AGENT_PATH.exists():
                    AGENT_PATH.unlink()
                else:
                    write_login_item(AGENT_PATH, agent_program(installed_app(), _executable()))
            except OSError as e:
                rumps.alert("Không đổi được mục Mở cùng máy Mac", str(e))
            self.refresh()

        def open_log(self, _sender: Any) -> None:
            subprocess.Popen(["/usr/bin/open", "-a", "Console", str(LOG_PATH)])

        def restart(self, _sender: Any) -> None:
            log.info("restart requested from the menu")
            _shutdown()
            from Foundation import NSBundle

            bundle = NSBundle.mainBundle()
            if bundle.bundleIdentifier():
                # Relaunch through the app bundle, so the new process keeps the app's identity
                # (macOS may hide the menu bar icon of a bare python process).
                subprocess.Popen(["/bin/sh", "-c", 'sleep 1; exec /usr/bin/open -n "$0"', bundle.bundlePath()])
                rumps.quit_application()
                return
            os.execv(sys.executable, [sys.executable, _executable(), "menubar"] + (["-v"] if verbose else []))

        def quit(self, _sender: Any) -> None:
            _shutdown()
            rumps.quit_application()

    def _shutdown() -> None:
        nonlocal companion
        if companion is not None:
            c, companion = companion, None
            try:
                c.close()
            except Exception:  # noqa: BLE001
                log.exception("error while stopping the companion")

    App().run()
    _shutdown()
    return 0


def _executable() -> str:
    """Path of the installed ``voiceover-companion`` script running this process."""
    argv0 = Path(sys.argv[0])
    if argv0.name == "voiceover-companion" and argv0.exists():
        return str(argv0.resolve() if not argv0.is_absolute() else argv0)
    return str(Path("~/.local/bin/voiceover-companion").expanduser())
