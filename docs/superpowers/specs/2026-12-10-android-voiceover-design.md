# VoiceOver Stremio for Android: design

## Intent

The user watches Stremio on an Android phone, at home and outside, with no Mac
around. They want the same Vietnamese voice-over they get on the Mac: a voice
reads the Vietnamese subtitles in time with the film, and the film's sound drops
while it speaks.

Stremio on Android takes no plugins, so a separate app runs next to it.

## Checked facts (Stremio 2.3.2 on an Android 16 emulator, 2026-12-10)

- Stremio publishes a MediaSession, `com.stremio.one/PlayerMediaSession`.
  - `PlaybackState`: state PLAYING/PAUSED, `position` in ms, `lastPositionUpdateTime`, `speed`.
  - Metadata gives the title and subtitle. For an episode this was "Ghosts" and "Pilot".
- Stremio's streaming server listens on `*:11470` and other apps can read it.
  - `/stats.json` lists the active torrents by infohash, with the torrent name.
  - `/<infohash>/stats.json` has `files[]` (name, length).
  - `/<infohash>/<idx>/stats.json` has `streamName` and `streamProgress`.
  - Example: `Ghosts.2021.S01E01.1080p.BluRay.x265-RARBG[eztv.re].mp4` had progress 0.12. The other files were near 0.
- Google TTS (`com.google.android.tts`) is on the emulator image.

## Goals

1. **Watch.** Watch Stremio's MediaSession and follow play, pause, seek and speed in real time.
2. **Identify.** Work out which film or episode is playing.
   - First from the streaming server: take the file with the highest `streamProgress` in the active torrent. Parse it into title, year, season and episode, then look it up on Cinemeta to get the IMDb id. This is the same pipeline as the Mac, `identify/`.
   - Fallback, when no torrent is active (for example a debrid or HTTP stream): use the MediaSession title and subtitle. Search Cinemeta by title. For a series, match the subtitle to the episode name in the Cinemeta meta to get the season and episode.
3. **Subtitles.** Fetch Vietnamese subtitles from `https://opensubtitles-v3.strem.io` and rank them against the filename. Then parse SRT/VTT and clean the cues: drop credits and sound tags. Port the Mac logic: `subs/fetch.py`, `subs/parse.py`, `subs/clean.py`.
4. **Speak.**
   - Use Android `TextToSpeech` with locale vi-VN.
   - Synthesize a few cues ahead to files to learn each cue's length.
   - Play each cue at its start time. If a clip is longer than the gap, raise the speech rate, up to a cap (port `tts/fit.py`).
   - Skip cues that come too late (port `planner.py`: max lag, voice busy).
5. **Duck.** Request `AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK` while a cue speaks and abandon it after, so Android lowers the film.
6. **Show status.** A foreground service with a notification:
   - "Đang thuyết minh: <title>", plus a pause/resume action.
   - Short notices such as "Không tìm thấy phụ đề tiếng Việt" or "Đang dùng phụ đề: <file>".
7. **One-screen app.**
   - On/off switch.
   - A button to grant notification access. Android requires this to read other apps' MediaSessions.
   - A check that a Vietnamese TTS voice is installed, with a link to install it if missing.
   - Speech rate and a "Thử giọng" button.
   - Current status.

## Non-goals

- No Mac, no network services of our own. The phone does everything.
- No translation. Vietnamese subtitles only, like films on the Mac.
- No Android TV, no picking a subtitle by hand (maybe later).
- No VieNeu voice. The Mac's neural model is far too heavy for a phone, so the voice is Google's Vietnamese voice.

## Anti-goals

- Draining the battery or network while Stremio is not playing. Watch only while a Stremio session is active, and stop the foreground service when it ends.
- Talking over the film out of sync. Skipping a line is better than reading it late.
- Asking for permissions it does not need. Only notification access, internet and foreground service.

## Constraints

- Kotlin, single Android app module, minSdk 26 (Android 8), target/compile SDK 36. Few dependencies: AndroidX core and coroutines; plain `HttpURLConnection` is enough.
- It lives in this repo under `android-app/`, built with the Gradle wrapper. The JDK is 17.
- It is distributed as an APK on GitHub Releases (sideload). No Play Store for now.
- Logic ported from Python keeps the same behaviour and gets JVM unit tests mirroring the Python tests: planner, fit, clean, parse, rank, filename guess.
- All user-facing text is Vietnamese.

## Approaches considered

1. **App next to Stremio, reads its MediaSession (chosen by the user).** Works anywhere, no Mac. Costs a new Kotlin app, and the voice is Google's.
2. **Mac as a Stremio addon that mixes the voice into the stream.** Reuses the companion and its VieNeu voice. Rejected: it needs the Mac on and on the same network, and the user also watches outside.
3. **External player script (mpv-android).** Rejected: Stremio's own player would not work, and scripting on Android has no TTS or HTTP.

## Left to the builder

- How far ahead to synthesize, the cache size, and the exact speech-rate cap. Start from the Mac defaults.
- The fuzzy matching details for the title fallback.
- Layout and look of the one screen.
- Whether other players that publish a MediaSession (VLC, mpv) are also accepted. Allow it if it costs nothing.

## Risks to check first (spike in the plan's first task)

- Whether Stremio's player lowers its volume on our transient duck request (Android ducks it automatically unless the player handles ducking itself), or pauses instead. If it pauses, speak without asking for audio focus (no ducking) and tell the user to lower the film themselves.
- Whether a Vietnamese voice is installed or downloadable in Google TTS.
