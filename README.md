<p align="center">
  <img src="docs/images/icon.png" width="128" alt="VoiceOver Stremio icon">
</p>

<h1 align="center">VoiceOver Stremio</h1>

<p align="center">
  Vietnamese voice-over for Stremio films in IINA, read aloud on your Mac.<br>
  <a href="https://github.com/tvpsoft/VoiceOverStremio/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/tvpsoft/VoiceOverStremio"></a>
  <img alt="macOS Apple silicon" src="https://img.shields.io/badge/macOS-Apple%20silicon-black?logo=apple">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>

<p align="center"><b>English</b> · <a href="README.vi.md">Tiếng Việt</a></p>

VoiceOver Stremio reads Vietnamese subtitles aloud as a voice-over, the way Vietnamese TV dubs films ("thuyết minh"). It works while you watch Stremio content in [IINA](https://iina.io) on a Mac. The voice is generated on your own machine with [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS); nothing is sent to a cloud TTS service.

- Finds Vietnamese subtitles for the film by itself, through the OpenSubtitles addon that Stremio uses.
- Shows those subtitles in IINA and reads them in time with the film.
- Lowers the film's sound while the voice speaks, then brings it back. IINA's volume control is left alone.
- If a line's voice is not ready in time, that line is skipped instead of drifting out of sync.
- If the helper program stops, the film keeps playing normally.
- Also works for **YouTube in Chrome or Firefox**, with YouTube's auto-translation to Vietnamese when a video has no Vietnamese subtitles.

> This is an independent hobby project. It is not affiliated with Stremio, IINA, OpenSubtitles or VieNeu-TTS.

## Quick install

On an Apple silicon Mac with [Homebrew](https://brew.sh), paste this into Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/tvpsoft/VoiceOverStremio/main/scripts/bootstrap.sh | bash
```

It installs what is missing (uv, Node.js, git, IINA, Stremio), downloads the project to `~/VoiceOverStremio`, installs the voice program and the **VoiceOver Stremio** menu bar app, and opens the IINA plugin for you to install. Run the same command again to update.

Never used Terminal? The **[beginner's install guide](docs/install-guide.md)** goes step by step. The IINA plugin alone is also on the [Releases page](https://github.com/tvpsoft/VoiceOverStremio/releases/latest), but it needs the voice program installed by the command above.

## How it works

<p align="center"><img src="docs/images/architecture.svg" width="760" alt="Stremio opens the film in IINA; the IINA plugin reports playback to the VoiceOver Stremio app, which fetches Vietnamese subtitles from OpenSubtitles, synthesizes the voice with VieNeu-TTS and plays it on your speakers or headphones"></p>

There are two parts:

- **Browser extension** (`browser-extension/`). The same role for YouTube in Chrome and Firefox: it reads YouTube's Vietnamese (or auto-translated) subtitles and sends them with the playback position.
- **IINA plugin** (`iina-plugin/`). It tells the companion what is playing and where playback is. It loads the subtitle track and lowers the film's sound while the voice speaks.
- **Companion** (`companion/`). A local Python service. It identifies the film, downloads the subtitles, synthesizes and caches the speech, and plays it on your current audio output.

See [docs/system-architecture.md](docs/system-architecture.md) for the details.

## Requirements

- macOS on Apple Silicon (built and tested on an M2 Max)
- [IINA](https://iina.io) 1.4 or later
- [Stremio](https://www.stremio.com) with the OpenSubtitles addon, and IINA set as its external player: Stremio → Settings → Player → External player → IINA
- [uv](https://docs.astral.sh/uv/) (`brew install uv`)
- Node.js, to build the plugin and run its tests

## Install from source

This is what the quick install does, step by step.

```bash
git clone https://github.com/tvpsoft/VoiceOverStremio.git
cd VoiceOverStremio
scripts/install.sh
```

The script installs the companion as `~/.local/bin/voiceover-companion` and builds `build/VoiceOver.iinaplugin-<version>.iinaplgz`.

1. Double-click the `.iinaplgz` file to install the plugin in IINA.
2. In IINA → Settings → Plugins, make sure **VoiceOver Stremio** is enabled.
3. Restart IINA.

For development, `scripts/install.sh --dev` links the plugin instead of packing it.

The first time the companion starts, it downloads the VieNeu model (about 30 seconds).

## Usage

1. Press Play in Stremio. The film opens in IINA.
2. The plugin starts the companion if it is not already running.
3. A message in the corner of the screen shows the subtitle search, then "Đã tải phụ đề: …" once the subtitles are downloaded.
4. The Vietnamese subtitle track appears and the voice-over starts.

| Shortcut | Action |
|---|---|
| `Ctrl+Alt+V` | Turn the voice-over on or off |
| `Ctrl+Alt+[` | Voice 50 ms earlier |
| `Ctrl+Alt+]` | Voice 50 ms later |

The timing offset is saved separately for each audio device, so speakers and Bluetooth headphones each keep their own. IINA's own subtitle-delay shortcuts move the text and the voice together.

### Menu bar app

`scripts/install.sh` also creates **VoiceOver Stremio.app** (in `/Applications`) and starts it. It runs the companion in the background with an icon in the macOS menu bar, so no Terminal window is needed. The plugin opens it by itself when you play a film.

<p align="center"><img src="docs/images/menu.svg" width="420" alt="Menu of the VoiceOver Stremio menu bar icon: status, film, voice-over on/off, voice, open at login, open log, restart, quit"></p>

The menu (in Vietnamese) shows: status · voice · audio device; the film playing; voice-over on/off (**Thuyết minh bật**); the voice (**Giọng đọc**, 25 voices); start at login (**Mở cùng máy Mac**); open log, restart, quit.

The icon shows the state: hourglass while the voice model loads, waveform when ready (filled while speaking), crossed-out speaker when the voice-over is off, warning triangle on an error. The log is in `~/Library/Logs/VoiceOverStremio/companion.log`.

To run the companion in a terminal instead (quit the app first):

```bash
voiceover-companion serve -v
```

## YouTube in Chrome or Firefox

The same voice-over works for YouTube videos in the browser, through the **VoiceOver Stremio for YouTube** extension (`browser-extension/`). It needs the menu bar app running, like the IINA plugin.

- It uses the video's Vietnamese subtitles. When a video has none, it uses YouTube's own **auto-translation to Vietnamese** of its English (or other) subtitles, so most videos with subtitles can be read.
- The Vietnamese subtitles also show on the video (switch this off in the extension's pop-up).
- The video's sound is lowered while the voice speaks. Ads are skipped: the voice waits for the video.
- The extension's pop-up turns the voice-over on or off. The voice is chosen in the menu bar app.

Get the extension from the project folder (`browser-extension/src`, after the quick install), or download **[voiceover-youtube-0.3.7.zip](https://github.com/tvpsoft/VoiceOverStremio/releases/download/v0.3.0/voiceover-youtube-0.3.7.zip)** from the [v0.3.0 release](https://github.com/tvpsoft/VoiceOverStremio/releases/tag/v0.3.0) and unzip it into a folder you keep.

**Chrome** (or Edge, Brave, Arc):

1. Open `chrome://extensions` and switch on **Developer mode** (top right).
2. Click **Load unpacked** and choose the `browser-extension/src` folder in the project (`~/VoiceOverStremio/browser-extension/src` after the quick install), or the unzipped folder.
3. In the extension's **Details**, under **Site access**, make sure both `https://www.youtube.com/*` and `http://127.0.0.1:47811/*` are switched on.
4. Open a YouTube video. A notice in the corner of the video shows which subtitle is read.

One player at a time has the voice-over: the one that opened it last. IINA left open in the background does not disturb YouTube; pressing Play in IINA (after a pause) takes the voice-over back.

**Firefox** (128 or later): open `about:debugging#/runtime/this-firefox`, click **Load Temporary Add-on…** and choose `browser-extension/src/manifest.json` (or the downloaded `.zip` itself). Then click the extension's icon and press **Cho phép truy cập YouTube và app** (Firefox does not grant site access by itself), and reload the YouTube tab. Firefox removes temporary add-ons when it quits; to keep it, sign `build/voiceover-youtube-<version>.zip` as an unlisted add-on on [addons.mozilla.org](https://addons.mozilla.org/developers/).

The extension only talks to `127.0.0.1:47811` on your Mac; the subtitles come from YouTube itself.

## Stremio on Android

An Android app, `android-app/`, does the same on a phone, with no Mac needed, at home or outside. It runs next to Stremio:

1. It reads where Stremio's player is: playing, paused or seeking, and the film and episode.
2. It finds the film from Stremio's own streaming server, or from the title.
3. It fetches Vietnamese subtitles from OpenSubtitles.
4. It reads each line with Android's Vietnamese voice (Google), and Android lowers the film while it speaks.

Install:

1. On the phone, download **[voiceover-stremio-android-0.1.1.apk](https://github.com/tvpsoft/VoiceOverStremio/releases/download/android-v0.1.1/voiceover-stremio-android-0.1.1.apk)** (from the [Android release](https://github.com/tvpsoft/VoiceOverStremio/releases/tag/android-v0.1.1)) and open it. Allow installing from that source when Android asks. To update later, install the newer APK the same way; your settings stay.
2. Open **VoiceOver Stremio**. Tap **Cấp quyền đọc trình phát** and switch the app on under *Notification access*. This is how it reads Stremio's playback position; it reads nothing else.
3. If the screen shows **Cài giọng tiếng Việt**, tap it and install the Vietnamese voice of Google's speech engine. Pick a voice under **Giọng đọc** and tap **Thử giọng** to hear it.
4. Open Stremio and play as usual. A notification "Đang thuyết minh: …" appears, with a button to pause the voice-over.

Do not open the app while watching: Stremio pauses its film when another app comes to the front. The notification is enough.

Needs Android 8 or later. Build it yourself: `scripts/build-android.sh`. It needs Android Studio, runs the tests and prints the APK path.

## Configuration

**Voice:** IINA → Settings → Plugins → VoiceOver Stremio → **Preferences** lists the 25 VieNeu voices. A new choice applies to the upcoming lines without reopening the film.

The settings file is optional: `~/.config/voiceover-stremio/config.toml`. Any key you leave out uses its default.

| Key | Default | Meaning |
|---|---|---|
| `voice` | `"Hải Đăng"` | Default VieNeu voice (the plugin's voice setting overrides it) |
| `tts_model` | `"v3turbo"` | `"v3turbo"`, or `"v3nano"` (lighter, for slower machines) |
| `duck_ratio` | `0.30` | Film volume while the voice speaks (0 to 1) |
| `max_speedup` | `1.3` | Most the voice may be sped up to fit a gap |
| `max_lag_s` | `2.0` | Skip a line if its voice would start later than this (seconds) |
| `lookahead_s` | `90.0` | How far ahead to synthesize (seconds) |
| `port` | `47811` | Companion port, on 127.0.0.1 only |
| `cache_dir` | `~/Library/Caches/VoiceOverStremio` | Voice and subtitle cache |
| `[device_offsets_ms]` | `{}` | Timing offset per audio device, written by the shortcuts |

## Troubleshooting

- **No subtitles found.** Load a Vietnamese subtitle in IINA yourself (Subtitles → Load / Online). The voice follows it.
- **No voice.** Look at the menu bar icon: an hourglass means the model is still loading, a warning triangle means an error (menu → Mở nhật ký shows the log). Without the app, run `voiceover-companion serve -v` and read the log.
- **Nothing happens at all.** Check that the plugin is enabled in IINA → Settings → Plugins.
- **Voice early or late on Bluetooth.** Adjust it with `Ctrl+Alt+[` / `Ctrl+Alt+]`.
- **Port already in use.** Change `port` in the config file and the plugin's `port` preference.
- **Clear the cache.** `rm -rf ~/Library/Caches/VoiceOverStremio` (about 50–100 MB per film; rebuilt as you watch).

## Known limits

- One IINA window at a time: two windows share one companion session.
- Films in IINA: only Vietnamese subtitles are read; there is no translation. YouTube uses its own auto-translation.
- YouTube: one tab at a time has the voice-over (the tab that plays last takes it).
- Ad blockers (AdGuard and others) can break YouTube's own subtitles. The extension then fetches the subtitle itself, so the voice-over usually still works; if a video still says "Phụ đề YouTube trống", turn the blocker off for youtube.com.
- Android: Google's Vietnamese voice, not the Mac's VieNeu voice; tested with Stremio 2.3.2; films whose Vietnamese subtitles are missing on OpenSubtitles get no voice-over.
- More in [docs/project-roadmap.md](docs/project-roadmap.md).

## Development

```bash
cd companion && uv run pytest -q
node --test iina-plugin/test/lib.test.js iina-plugin/test/main.test.js browser-extension/test/lib.test.js
scripts/build-plugin.sh
scripts/build-extension.sh
```

- Design: [docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md](docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md)
- Codebase map: [docs/codebase-summary.md](docs/codebase-summary.md)
- Manual test checklist: [docs/manual-test.md](docs/manual-test.md)

Most design documents are in Vietnamese. Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Third-party parts keep their own licenses:

- VieNeu-TTS code is Apache-2.0. Its model weights are downloaded from the upstream project when the companion first starts, and their own license applies.
- Subtitles come from OpenSubtitles and their uploaders. Follow their terms of use.
