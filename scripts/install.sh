#!/usr/bin/env bash
# Cài VoiceOver Stremio: companion (uv tool) + plugin IINA.
# Dùng: scripts/install.sh [--dev]   (--dev: symlink plugin để phát triển; mặc định: đóng gói .iinaplgz)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IINA_APP="/Applications/IINA.app"
DEV=0
for arg in "$@"; do
  case "$arg" in
    --dev) DEV=1 ;;
    -h|--help) echo "Usage: $0 [--dev]"; exit 0 ;;
    *) echo "Tham số lạ: $arg" >&2; exit 2 ;;
  esac
done

[ "$(uname -s)" = "Darwin" ] || { echo "Chỉ hỗ trợ macOS." >&2; exit 1; }
command -v uv >/dev/null 2>&1 || { echo "Thiếu 'uv'. Cài: https://docs.astral.sh/uv/ (brew install uv)" >&2; exit 1; }
[ -d "$IINA_APP" ] || { echo "Không thấy $IINA_APP. Cài IINA >= 1.4 trước." >&2; exit 1; }

IINA_VER="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$IINA_APP/Contents/Info.plist" 2>/dev/null || echo 0)"
IINA_MAJOR="${IINA_VER%%.*}"; IINA_REST="${IINA_VER#*.}"; IINA_MINOR="${IINA_REST%%.*}"
if [ "${IINA_MAJOR:-0}" -lt 1 ] 2>/dev/null || { [ "${IINA_MAJOR:-0}" -eq 1 ] && [ "${IINA_MINOR:-0}" -lt 4 ]; } 2>/dev/null; then
  echo "CẢNH BÁO: IINA $IINA_VER < 1.4, có thể không hỗ trợ plugin." >&2
fi

echo "==> Cài companion"
uv tool install --force --reinstall-package voiceover "$ROOT/companion"

echo "==> Build plugin"
"$ROOT/scripts/build-plugin.sh"

if [ "$DEV" -eq 1 ]; then
  echo "==> Link plugin (dev)"
  "$ROOT/scripts/link-plugin.sh"
else
  echo "==> Đóng gói plugin"
  rm -f "$ROOT"/build/VoiceOver.iinaplugin-*.iinaplgz
  # iina-plugin chỉ nhận đường dẫn tương đối từ thư mục cha
  (cd "$ROOT/build" && "$IINA_APP/Contents/MacOS/iina-plugin" pack VoiceOver.iinaplugin)
  PKG="$(ls -t "$ROOT"/build/VoiceOver.iinaplugin-*.iinaplgz 2>/dev/null | head -1 || true)"
  [ -n "$PKG" ] || { echo "Không thấy file .iinaplgz trong $ROOT/build" >&2; exit 1; }
  echo "Đã tạo: $PKG"
  echo "Bấm đúp file đó để cài vào IINA (hoặc: open \"$PKG\")."
fi

echo "==> Đóng gói tiện ích YouTube"
EXT_ZIP="$("$ROOT/scripts/build-extension.sh")" && echo "Đã tạo: $EXT_ZIP" || true

echo "==> Tạo app thanh menu"
APP_PATH="$("$ROOT/scripts/make-app.sh")"
echo "Đã tạo: $APP_PATH"
open -g "$APP_PATH" || true

cat <<'MSG'

Xong. Bước tiếp:
  1. Stremio -> Settings -> Player -> External player = IINA.
  2. Khởi động lại IINA (Preferences -> Plugins phải có "VoiceOver Stremio"; cấp quyền khi được hỏi).
  3. Lần chạy đầu companion tải model VieNeu (~30 s); sau đó xem phim bình thường.
  4. Biểu tượng VoiceOver Stremio đã có trên thanh menu; bật "Mở cùng máy Mac" trong menu đó
     để nó tự chạy khi đăng nhập.
  5. YouTube trên Chrome: mở chrome://extensions, bật "Developer mode", bấm "Load unpacked" và
     chọn thư mục browser-extension/src trong thư mục dự án. (Firefox: xem README.)
MSG
