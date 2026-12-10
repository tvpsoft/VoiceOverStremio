# Deployment guide

Cài cục bộ trên Mac của người dùng, không có server.

## Cài
```bash
scripts/install.sh          # companion + build/VoiceOver.iinaplugin-<ver>.iinaplgz (vd -0.1.0), bấm đúp để cài
scripts/install.sh --dev    # companion + symlink plugin
```
Script kiểm tra macOS, `uv`, `/Applications/IINA.app` (cảnh báo nếu < 1.4), chạy `uv tool install --force --reinstall-package voiceover ./companion` (-> `~/.local/bin/voiceover-companion`), build plugin (`scripts/build-plugin.sh`), rồi link (dev) hoặc `iina-plugin pack` (chạy từ build/, in đường dẫn .iinaplgz). Không tự khởi động companion.

Sau cài: Stremio -> Settings -> Player -> External player = IINA; khởi động lại IINA.

## Chạy
`install.sh` tạo `/Applications/VoiceOver Stremio.app` (`scripts/make-app.sh`, cần clang: biên dịch `macos-app/launcher.c` nhúng Python của uv tool, để biểu tượng thanh menu thuộc về app): chạy `voiceover-companion menubar` (biểu tượng thanh menu, log ở `~/Library/Logs/VoiceOverStremio/companion.log`). Plugin mở app khi phát phim, không có app thì chạy `voiceover-companion serve`. Chạy tay: `voiceover-companion serve -v`. Kiểm tra: `curl 127.0.0.1:47811/health`. Lần đầu tải model VieNeu (~30 s).

## Cập nhật / gỡ
- Cập nhật: `git pull && scripts/install.sh [--dev]`.
- Gỡ: `uv tool uninstall voiceover`; xoá plugin trong IINA Preferences -> Plugins; tuỳ chọn xoá `~/.config/voiceover-stremio/`, `~/Library/Caches/VoiceOverStremio/`.

Kiểm tay: `docs/manual-test.md`.
