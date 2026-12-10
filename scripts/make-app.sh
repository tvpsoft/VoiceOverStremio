#!/usr/bin/env bash
# Tạo "VoiceOver Stremio.app": app nhỏ trên thanh menu, chạy `voiceover-companion menubar`.
# Dùng: scripts/make-app.sh [thư-mục-đích]   (mặc định /Applications, không ghi được thì ~/Applications)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="VoiceOver Stremio"
DEST="${1:-}"
if [ -z "$DEST" ]; then
  if [ -w /Applications ]; then DEST=/Applications; else DEST="$HOME/Applications"; fi
fi
VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "$ROOT/companion/pyproject.toml" | head -1)"
APP="$DEST/$NAME.app"

# Thoát bản đang chạy (nếu có) trước khi thay app.
pkill -f "voiceover-companion menubar" 2>/dev/null || true

mkdir -p "$DEST"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>$NAME</string>
  <key>CFBundleDisplayName</key><string>$NAME</string>
  <key>CFBundleIdentifier</key><string>com.tvpsoft.voiceover-stremio</string>
  <key>CFBundleExecutable</key><string>voiceover-stremio</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>LSUIElement</key><true/>
</dict>
</plist>
PLIST

cat > "$APP/Contents/MacOS/voiceover-stremio" <<'SH'
#!/bin/sh
# Chạy chương trình phụ ở chế độ thanh menu (cài bằng scripts/install.sh).
BIN="$HOME/.local/bin/voiceover-companion"
if [ ! -x "$BIN" ]; then
  /usr/bin/osascript -e 'display alert "VoiceOver Stremio" message "Chưa cài chương trình phụ. Hãy chạy scripts/install.sh trong thư mục dự án."' >/dev/null 2>&1
  exit 1
fi
exec "$BIN" menubar
SH
chmod +x "$APP/Contents/MacOS/voiceover-stremio"
codesign --force --sign - "$APP" >/dev/null 2>&1 || true
echo "$APP"
