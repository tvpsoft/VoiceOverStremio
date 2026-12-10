# Beginner's install guide

**English** · [Tiếng Việt](install-guide.vi.md)

This guide is for people who have never used Terminal. Go from top to bottom; each step is done once. It takes about 20–30 minutes, mostly waiting for downloads.

When you are done, pressing Play on a film in Stremio opens it in IINA with Vietnamese subtitles and a Vietnamese voice-over.

## What you need

- A Mac with an Apple chip (M1, M2, M3, M4…). Check:  → About This Mac. The "Chip" line must say "Apple M…".
- An Internet connection, to download the programs and the voice.
- Your Mac login password.

## Step 1. Open Terminal

Terminal is where you type commands.

1. Press `Cmd + Space`, type `Terminal`, press `Enter`.
2. A text window opens. In the steps below, when you see a command box, **copy the whole box**, **paste it into Terminal** (`Cmd + V`) and press `Enter`.

When Terminal asks for `Password:`, type your Mac login password and press `Enter`. **Nothing shows while you type**; that is normal.

## Step 2. Install Homebrew

Homebrew installs the other tools with one command each. If you already have it (`brew --version` prints a version number), skip this step.

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Follow the on-screen text (press `Enter` to agree, type your password). At the end Homebrew prints **Next steps** with 2–3 commands starting with `echo` and `eval`. **Copy and run exactly those commands**, then close Terminal and open it again.

Check:

```bash
brew --version
```

You should see `Homebrew 4…`.

## Step 3. Install IINA, Stremio and the tools

```bash
brew install --cask iina stremio
brew install uv node git
```

- **IINA**: the video player.
- **Stremio**: the app that finds and plays films.
- **uv**, **node**, **git**: tools used to install VoiceOver Stremio.

If IINA or Stremio is already installed, Homebrew says so; that is fine.

## Step 4. Set up Stremio

1. Open **Stremio** and sign in (or create a free account).
2. Install the subtitle addon: go to **Addons**, search for `OpenSubtitles`, press **Install**. Skip this if it is already installed.
3. Make IINA the player: **Settings** (gear icon) → **Player** → **External player** (or "Play in external player") → **IINA**.

## Step 5. Download and install VoiceOver Stremio

> **Shortcut:** one command does Step 3 and the rest of Step 5 (you still need Homebrew from Step 2 and the Stremio setup from Step 4):
> ```bash
> curl -fsSL https://raw.githubusercontent.com/tvpsoft/VoiceOverStremio/main/scripts/bootstrap.sh | bash
> ```
> If you use it, skip the rest of Step 5 and go to Step 6.

```bash
cd ~
git clone https://github.com/tvpsoft/VoiceOverStremio.git
cd VoiceOverStremio
bash scripts/install.sh
```

This downloads the project into a `VoiceOverStremio` folder in your home folder, installs the companion program and builds the IINA plugin file. It takes a few minutes. When it finishes you see **Xong.** ("Done") and a line `Đã tạo: …/VoiceOver.iinaplugin-….iinaplgz` ("Created: …").

> If macOS asks to install the "command line developer tools" when `git` runs, press **Install**, wait for it to finish, then run the box above again.

## Step 6. Install the plugin in IINA

```bash
open ~/VoiceOverStremio/build/VoiceOver.iinaplugin-*.iinaplgz
```

1. IINA opens and asks whether to install the plugin: press **Install**. If IINA asks for permissions (show messages, network, read files), allow them.
2. Go to **IINA → Settings… → Plugins**. **VoiceOver Stremio** must be in the list and **its checkbox must be ticked**. Tick it if it is not.
3. Quit IINA completely (`Cmd + Q`).

## Step 7. Try it

1. Open Stremio, pick a film or an episode, press **Play**.
2. The film opens in IINA. In the corner of the screen you see, in order:
   - `Đang tìm phụ đề tiếng Việt…` ("Searching for Vietnamese subtitles…")
   - `Đã tải phụ đề: <subtitle file name>` ("Subtitles downloaded")
3. Vietnamese subtitles appear and the voice-over starts. The film's sound gets quieter while the voice speaks.

**The first time** is slower: the program downloads the VieNeu voice from the Internet, which can take a few minutes. Lines spoken during that time are not read. After that, the voice loads in a few seconds.

## Step 8 (optional). YouTube in Chrome or Firefox

In Chrome: open `chrome://extensions`, switch on **Developer mode** (top right), click **Load unpacked** and choose the folder `VoiceOverStremio/browser-extension/src` in your home folder. Then open any YouTube video: a notice in its corner says which subtitle is read, and the voice-over starts. Firefox: see the README.

No voice? In the extension's **Details** → **Site access**, switch on both `youtube.com` and `127.0.0.1`, press ↻ and reload the YouTube page.

## Everyday use

You do not need Terminal any more. Press Play in Stremio as usual; the plugin starts the voice program by itself.

The **VoiceOver Stremio** waveform icon sits in the menu bar (top right of the screen). Click it to see the status, turn the voice-over on or off, change the voice or quit. Tick **Mở cùng máy Mac** ("Open at login") in that menu so it starts whenever you log in.

| Keys | Action |
|---|---|
| `Ctrl + Option + V` | Voice-over on/off |
| `Ctrl + Option + [` | Voice a little earlier |
| `Ctrl + Option + ]` | Voice a little later |

**Change the voice:** IINA → Settings… → Plugins → select **VoiceOver Stremio** → **Preferences** tab → pick a voice (25 male/female voices with Northern, Central and Southern accents). Upcoming lines use it right away and the corner of the screen shows `Giọng đọc: <name>`.

With Bluetooth headphones (AirPods, Galaxy Buds…) the voice is usually late compared to the text. Press `Ctrl + Option + [` a few times until it matches. The setting is remembered separately for each headphone and speaker.

## If something goes wrong

| What you see | What to do |
|---|---|
| No message in the corner of the screen | Check Step 6, item 2: the plugin must be enabled. Quit IINA with `Cmd + Q` and open the film again. |
| `Không kết nối được chương trình thuyết minh` ("Cannot reach the voice-over program") | Run `bash ~/VoiceOverStremio/scripts/install.sh` again, quit IINA (`Cmd + Q`), open the film again. |
| `Không tìm thấy phụ đề tiếng Việt — hãy chọn phụ đề trong IINA` ("No Vietnamese subtitles found — pick one in IINA") | OpenSubtitles has no Vietnamese subtitles for this film. In IINA use **Subtitles → Find Online Subtitles** or **Load External Subtitle…** to load a Vietnamese one; the voice follows it. |
| Subtitles but no voice | Wait a little longer (the first run downloads the voice). Check the Mac's volume and which speaker or headphone is selected. |
| Voice out of step with the text | Adjust with `Ctrl + Option + [` or `]`. |

Still stuck? Click the menu bar icon → **Mở nhật ký** ("Open log"), open the film again and watch the text. You can [open an issue](https://github.com/tvpsoft/VoiceOverStremio/issues/new/choose) and paste that text (remove anything you do not want public).

## Updating

```bash
cd ~/VoiceOverStremio
git pull
bash scripts/install.sh
open build/VoiceOver.iinaplugin-*.iinaplgz
```

Then quit IINA (`Cmd + Q`) and open it again.

## Uninstalling

1. Click the menu bar icon → **Thoát** ("Quit").
2. IINA → Settings… → Plugins → select **VoiceOver Stremio** → **Uninstall**.
3. Run:

```bash
uv tool uninstall voiceover
rm -rf ~/VoiceOverStremio ~/Library/Caches/VoiceOverStremio ~/.config/voiceover-stremio ~/Library/Logs/VoiceOverStremio
rm -rf "/Applications/VoiceOver Stremio.app" ~/Library/LaunchAgents/com.tvpsoft.voiceover-stremio.plist
```
