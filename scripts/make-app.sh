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

# Thoát bản đang chạy (nếu có) trước khi thay app cài mặc định.
if [ -z "${1:-}" ]; then
  pkill -f "voiceover-companion menubar" 2>/dev/null || true
  pkill -f "$NAME.app/Contents/MacOS/voiceover-stremio" 2>/dev/null || true
fi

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
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST

EXE="$APP/Contents/MacOS/voiceover-stremio"
VENV_PY="$HOME/.local/share/uv/tools/voiceover/bin/python3"
CFG="$HOME/.local/share/uv/tools/voiceover/pyvenv.cfg"
BUILT=0
if [ -x "$VENV_PY" ] && [ -f "$CFG" ] && command -v clang >/dev/null 2>&1; then
  # Native launcher embedding Python: the menu bar icon then belongs to this app bundle
  # (recent macOS may hide icons of an anonymous python3 process).
  PY_HOME="$(sed -n 's/^home = //p' "$CFG")"
  PY_BASE="$(dirname "$PY_HOME")"
  PY_VER="$("$VENV_PY" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')"
  if clang -O2 -o "$EXE" "$ROOT/macos-app/launcher.c" \
      -I"$PY_BASE/include/python$PY_VER" -L"$PY_BASE/lib" -lpython"$PY_VER" \
      -Wl,-rpath,"$PY_BASE/lib" -DVENV_PYTHON="\"$VENV_PY\"" 2>/dev/null; then
    BUILT=1
  fi
  # App icon: SF Symbols waveform on a gradient, rendered with AppKit.
  ICON_TMP="$(mktemp -d)"
  if "$VENV_PY" "$ROOT/macos-app/make_icon.py" "$ICON_TMP/icon.png" 2>/dev/null; then
    mkdir -p "$ICON_TMP/AppIcon.iconset"
    for sz in 16 32 128 256 512; do
      sips -z $sz $sz "$ICON_TMP/icon.png" --out "$ICON_TMP/AppIcon.iconset/icon_${sz}x${sz}.png" >/dev/null
      sips -z $((sz * 2)) $((sz * 2)) "$ICON_TMP/icon.png" --out "$ICON_TMP/AppIcon.iconset/icon_${sz}x${sz}@2x.png" >/dev/null
    done
    iconutil -c icns "$ICON_TMP/AppIcon.iconset" -o "$APP/Contents/Resources/AppIcon.icns" || true
  fi
  rm -rf "$ICON_TMP"
fi
if [ "$BUILT" -eq 0 ]; then
  echo "Cảnh báo: không biên dịch được launcher (thiếu clang?); dùng script, biểu tượng có thể bị macOS ẩn." >&2
  cat > "$EXE" <<'SH'
#!/bin/sh
# Chạy chương trình phụ ở chế độ thanh menu (cài bằng scripts/install.sh).
BIN="$HOME/.local/bin/voiceover-companion"
if [ ! -x "$BIN" ]; then
  /usr/bin/osascript -e 'display alert "VoiceOver Stremio" message "Chưa cài chương trình phụ. Hãy chạy scripts/install.sh trong thư mục dự án."' >/dev/null 2>&1
  exit 1
fi
exec "$BIN" menubar
SH
  chmod +x "$EXE"
fi
codesign --force --sign - "$APP" >/dev/null 2>&1 || true
echo "$APP"
