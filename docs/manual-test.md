# Manual test: IINA plugin

## Setup (done)
- `uv tool install --editable ./companion` -> `~/.local/bin/voiceover-companion` exists.
- `scripts/link-plugin.sh` builds `build/VoiceOver.iinaplugin` (lib.js + main.src.js -> main.js, Info.json) and symlinks it to `~/Library/Application Support/com.colliderli.iina/plugins/VoiceOver.iinaplugin-dev`.
- IINA has no usable `require`, so main.js is a concatenation (see `scripts/build-plugin.sh`).

## Automated smoke (2026-12-10, no GUI)
Started `voiceover-companion serve`, curl against 127.0.0.1:47811:
- `GET /health` -> `{"ok": true, "engine": "loading"}` (engine still loading at first reply; session/state served meanwhile)
- `POST /session` url `https://example.invalid/Parasite.2019.720p.BluRay.x264-REGRET.mkv`, title `Parasite (2019)` -> `{"ok": true}` 200
- `POST /state` pos 0.5 -> `{"speaking": false, "osd": ["Đang tìm phụ đề tiếng Việt…"]}`
- pos 1.0 -> `{"speaking": false, "osd": []}`
- pos 2.0 -> `{"speaking": false, "osd": ["Đã tải phụ đề: parasite.2019.multi.1080p.bluray.x264-lost.srt"]}`
- pos 3.5 -> `{"speaking": false, "osd": []}`
- `POST /stop` -> `{"ok": true}` 200; companion stays alive after /stop (verified by controller); killed by PID.
Note: the subtitle found for the fake URL was matched by title/year only (a "multi" release), not the real file hash.

## GUI checklist (user to run)
Prep: Stremio -> Settings -> Player -> External player = IINA. Quit and restart IINA after linking (Preferences -> Plugins should list "VoiceOver Stremio"; grant permissions when asked). Shortcuts: toggle `Ctrl+Alt+v`, voice earlier `Ctrl+Alt+[`, later `Ctrl+Alt+]` (also in IINA Plugin menu).

- [ ] a. Open a movie with VI subtitles in Stremio (e.g. Parasite 2019) -> IINA opens; OSD shows "searching" then "subtitle loaded".
- [ ] b. Voice matches subtitle lines; movie audio ducks while speaking and returns afterwards, with no volume OSD and IINA's volume slider unchanged (ducking uses the `@vo_duck` audio filter).
- [ ] c. Pause, seek forward, seek back, speed 1.5x -> voice stops/resyncs correctly.
- [ ] d. Set `sub-delay` +1 s and -1 s -> voice follows the shift.
- [ ] e. Mid-movie run `pkill -f voiceover-companion` -> volume back to normal, movie keeps playing, one OSD "Không kết nối được chương trình thuyết minh" only.
- [ ] f. Switch output speakers <-> AirPods mid-movie; adjust with `Ctrl+Alt+[` / `Ctrl+Alt+]` -> OSD "Độ lệch <device>: <offset> ms".
- [ ] g. Movie with no VI subtitle -> OSD says not found; load a .srt manually in IINA -> voice starts.
- [ ] h. Torrent season pack, pick episode 3 -> subtitle for episode 3 is used.
- [ ] i. `Ctrl+Alt+v` toggles voice off/on (OSD from companion).
