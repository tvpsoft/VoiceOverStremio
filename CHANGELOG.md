# Changelog

## Unreleased

- Voice picker in IINA (Settings → Plugins → VoiceOver Stremio → Preferences); a change applies to upcoming lines without reopening the film. / Chọn giọng đọc ngay trong IINA.

## 0.1.0 — 2026-12-10

First public release. / Bản công khai đầu tiên.

- IINA plugin and Python companion reading Vietnamese subtitles aloud with VieNeu-TTS.
- Automatic Vietnamese subtitle search through Stremio's OpenSubtitles addon, with manual subtitle selection in IINA as fallback.
- Downloaded subtitles are shown in IINA as the "Tiếng Việt" track.
- Film audio is lowered through an mpv audio filter while the voice speaks, so IINA's volume and its on-screen volume display stay untouched.
- Per-device timing offset (`Ctrl+Alt+[` / `Ctrl+Alt+]`), on/off toggle (`Ctrl+Alt+V`).
