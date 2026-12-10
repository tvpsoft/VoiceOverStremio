# VoiceOver Stremio

Đọc phụ đề tiếng Việt thành giọng thuyết minh (VieNeu-TTS chạy local) khi xem phim Stremio bằng IINA trên Mac.

Luồng: Stremio -> mở IINA -> plugin IINA báo file/vị trí phát -> companion (Python, `127.0.0.1:47811`) tự tìm phụ đề tiếng Việt (OpenSubtitles qua Stremio), tạo giọng trước, phát đúng nhịp phim và giảm tiếng phim khi đang đọc. Companion lỗi thì phim vẫn chạy bình thường.

## Yêu cầu
- macOS (Apple Silicon), IINA >= 1.4, Stremio
- [`uv`](https://docs.astral.sh/uv/) (`brew install uv`), Node.js (build plugin)
- Stremio -> Settings -> Player -> External player = IINA

## Cài đặt
```bash
scripts/install.sh          # cài companion + đóng gói build/VoiceOver.iinaplugin-<ver>.iinaplgz (bấm đúp để cài)
scripts/install.sh --dev    # cài companion + symlink plugin (phát triển)
```
Sau đó khởi động lại IINA. Lần chạy đầu companion tải model VieNeu (~30 s).

## Cách dùng
Bấm Play trong Stremio. OSD báo đang tìm / đã tải phụ đề, giọng đọc tự chạy.

| Phím | Tác dụng |
|---|---|
| `Ctrl+Alt+v` | Bật/tắt thuyết minh |
| `Ctrl+Alt+[` | Giọng đọc sớm hơn 50 ms |
| `Ctrl+Alt+]` | Giọng đọc muộn hơn 50 ms |

Độ lệch lưu riêng cho từng thiết bị âm thanh (loa / AirPods).

## Cấu hình
File `~/.config/voiceover-stremio/config.toml` (tuỳ chọn; thiếu khoá thì dùng mặc định):

| Khoá | Mặc định | Ý nghĩa |
|---|---|---|
| `voice` | `"Hải Đăng"` | Giọng VieNeu |
| `tts_model` | `"v3turbo"` | `"v3turbo"` hoặc `"v3nano"` (nhẹ hơn, CPU yếu) |
| `duck_ratio` | `0.30` | Mức tiếng phim khi đang đọc |
| `max_speedup` | `1.3` | Tăng tốc tối đa để vừa khoảng trống |
| `max_lag_s` | `2.0` | Trễ quá mức này (giây) thì bỏ câu |
| `lookahead_s` | `90.0` | Tạo giọng trước bao nhiêu giây |
| `port` | `47811` | Cổng companion (127.0.0.1) |
| `cache_dir` | `~/Library/Caches/VoiceOverStremio` | Cache âm thanh |
| `[device_offsets_ms]` | `{}` | Độ lệch (ms) theo thiết bị, tự ghi bởi phím chỉnh |

## Xử lý sự cố
- **Không tìm thấy phụ đề**: chọn phụ đề tiếng Việt trong IINA (Subtitles -> Load/Online); giọng tự chạy theo.
- **Không có tiếng**: `curl 127.0.0.1:47811/health` phải trả `{"ok": true, ...}`. Nếu không, chạy `voiceover-companion serve -v` xem log. `engine: loading` nghĩa là model đang nạp.
- **Bluetooth lệch**: chỉnh bằng `Ctrl+Alt+[` / `]`.
- **Cổng bận**: đổi `port` trong config (và preference `port` của plugin).
- **Xoá cache âm thanh**: `rm -rf ~/Library/Caches/VoiceOverStremio` (khoảng 50–100 MB mỗi phim; tự tạo lại khi xem).

## Giới hạn
- Chỉ hỗ trợ một cửa sổ IINA tại một thời điểm: hai cửa sổ dùng chung một phiên companion nên sẽ tranh nhau.

## Phát triển
```bash
cd companion && uv run pytest -q
node --test iina-plugin/test/lib.test.js iina-plugin/test/main.test.js
```
Thiết kế: `docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md`. Tài liệu khác trong `docs/`.
