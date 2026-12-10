#!/usr/bin/env bash
# One-line installer / Cài một dòng:
#   curl -fsSL https://raw.githubusercontent.com/tvpsoft/VoiceOverStremio/main/scripts/bootstrap.sh | bash
#
# Checks the Mac, installs missing tools with Homebrew (uv, node, git, IINA, Stremio),
# downloads or updates the project in ~/VoiceOverStremio, runs scripts/install.sh and opens
# the IINA plugin package. Run it again later to update.
# Options (env): VOICEOVER_DIR=<folder>  SKIP_APPS=1 (do not install IINA/Stremio)  CHECK_ONLY=1
set -euo pipefail

REPO="https://github.com/tvpsoft/VoiceOverStremio.git"
DIR="${VOICEOVER_DIR:-$HOME/VoiceOverStremio}"

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
die() { printf '\n\033[31mLỗi / Error: %s\033[0m\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = "Darwin" ] || die "Chỉ chạy trên macOS. / macOS only."
[ "$(uname -m)" = "arm64" ] || die "Cần máy Mac chip Apple (M1 trở lên). / Needs an Apple silicon Mac."

if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    [ -x "$b" ] && eval "$("$b" shellenv)" && break
  done
fi
command -v brew >/dev/null 2>&1 || die "Chưa có Homebrew. Cài trước tại https://brew.sh rồi chạy lại lệnh này.
Homebrew is missing. Install it from https://brew.sh, then run this command again."

missing=()
for tool in uv node git; do command -v "$tool" >/dev/null 2>&1 || missing+=("$tool"); done
casks=()
if [ "${SKIP_APPS:-0}" != "1" ]; then
  [ -d /Applications/IINA.app ] || casks+=(iina)
  [ -d /Applications/Stremio.app ] || casks+=(stremio)
fi

if [ "${CHECK_ONLY:-0}" = "1" ]; then
  echo "brew: $(command -v brew)"
  echo "thiếu công cụ / missing tools: ${missing[*]:-không / none}"
  echo "thiếu ứng dụng / missing apps: ${casks[*]:-không / none}"
  echo "thư mục / folder: $DIR"
  exit 0
fi

if [ "${#missing[@]}" -gt 0 ]; then
  say "Cài công cụ / Installing tools: ${missing[*]}"
  brew install "${missing[@]}"
fi
if [ "${#casks[@]}" -gt 0 ]; then
  say "Cài ứng dụng / Installing apps: ${casks[*]}"
  brew install --cask "${casks[@]}"
fi

if [ -d "$DIR/.git" ]; then
  say "Cập nhật mã nguồn / Updating $DIR"
  git -C "$DIR" pull --ff-only
else
  [ -e "$DIR" ] && die "$DIR đã tồn tại nhưng không phải bản sao git. / exists but is not a git checkout."
  say "Tải mã nguồn / Downloading to $DIR"
  git clone --depth 1 "$REPO" "$DIR"
fi

say "Cài VoiceOver Stremio / Installing"
bash "$DIR/scripts/install.sh"

PKG="$(ls -t "$DIR"/build/VoiceOver.iinaplugin-*.iinaplgz 2>/dev/null | head -1 || true)"
if [ -n "$PKG" ]; then
  say "Mở gói plugin trong IINA / Opening the plugin in IINA"
  open "$PKG" || true
fi

cat <<'MSG'

Xong! / Done!
  1. Trong IINA bấm Install, rồi IINA → Settings → Plugins: bật "VoiceOver Stremio", khởi động lại IINA.
     In IINA press Install, then IINA → Settings → Plugins: enable "VoiceOver Stremio", restart IINA.
  2. Stremio → Settings → Player → External player = IINA; cài addon OpenSubtitles.
     Stremio → Settings → Player → External player = IINA; install the OpenSubtitles addon.
  3. Biểu tượng sóng âm trên thanh menu = VoiceOver Stremio đang chạy.
     The waveform icon in the menu bar means VoiceOver Stremio is running.
MSG
