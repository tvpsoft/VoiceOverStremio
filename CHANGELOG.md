# Changelog

## Android 0.1.0 — 2026-12-10

- **Stremio on Android**: app `android-app/` reads Vietnamese subtitles aloud in time with Stremio's player on the same phone, with Google's Vietnamese voice; the film is ducked while it speaks. No Mac needed. / Thuyết minh Stremio trên điện thoại Android.
- Finds the film from Stremio's streaming server (file name) or from the player's title and episode name; Vietnamese subtitles from OpenSubtitles v3, ranked against the file.
- Follows play, pause and seek; a notification with a pause button; one setup screen (notification access, Vietnamese voice, speech rate, try the voice).

## 0.3.0 — 2026-12-10

- **YouTube in Chrome and Firefox**: browser extension `browser-extension/` reads YouTube's Vietnamese subtitles, or YouTube's auto-translation to Vietnamese, with the same voice and ducking; skips ads, follows in-page navigation, one tab at a time. / Thuyết minh video YouTube trên Chrome và Firefox.
- `/session` accepts `cues` from the player and requires a JSON content type.
- TED-style "Translator:/Reviewer:" credit lines are not read.
- One player owns the session (`client` field): IINA open in the background no longer cancels a YouTube voice-over; IINA takes it back when playback resumes. Tabs no longer steal it from each other.
- Firefox: the companion answers CORS (incl. private-network preflight) for browser-extension origins only, so Firefox extensions can reach it; the pop-up asks for missing site access.
- YouTube subtitles no longer fail for good when the first caption request seen has no player token (often on Firefox): prefer token URLs, retry up to 3 times, retry the video after 20 s.
- YouTube with ad blockers (AdGuard): when the page's own subtitle request is blocked or comes back empty, the extension fetches it itself (background, YouTube host permission). Non-subtitle answers no longer cause a retry every second; failed videos retry at most 3 times, 20 s apart (also when no track is listed yet).
- Menu "Khởi động lại" relaunches the app bundle (keeps the menu bar icon).

## 0.2.0 — 2026-12-10

- One-line installer `scripts/bootstrap.sh` (installs missing tools, downloads, installs, updates). / Lệnh cài một dòng.
- README with app icon, diagram and menu illustration.
- Menu bar app `VoiceOver Stremio.app` (native launcher embedding Python, so macOS shows its menu bar icon under the app's own name; app icon included): runs the companion in the background with a status icon (state, film, on/off, voice, start at login, log, restart, quit). The plugin opens it when a film plays. / App trên thanh menu, chạy ngầm, không cần Terminal.
- The voice choice is shared by the menu bar and the IINA plugin preferences, and saved to `config.toml`.
- `-v` no longer floods the log with third-party debug lines.
- Voice picker in IINA (Settings → Plugins → VoiceOver Stremio → Preferences); a change applies to upcoming lines without reopening the film. / Chọn giọng đọc ngay trong IINA.

## 0.1.0 — 2026-12-10

First public release. / Bản công khai đầu tiên.

- IINA plugin and Python companion reading Vietnamese subtitles aloud with VieNeu-TTS.
- Automatic Vietnamese subtitle search through Stremio's OpenSubtitles addon, with manual subtitle selection in IINA as fallback.
- Downloaded subtitles are shown in IINA as the "Tiếng Việt" track.
- Film audio is lowered through an mpv audio filter while the voice speaks, so IINA's volume and its on-screen volume display stay untouched.
- Per-device timing offset (`Ctrl+Alt+[` / `Ctrl+Alt+]`), on/off toggle (`Ctrl+Alt+V`).
