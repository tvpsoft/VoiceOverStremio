# System architecture

```
Stremio --(URL phim)--> IINA + plugin JS --HTTP 127.0.0.1:47811--> companion (Python)
                                                                     |-> nhận dạng phim, tải phụ đề VI
                                                                     |-> VieNeu TTS (lookahead 90 s, cache)
                                                                     '-> phát ra loa đúng nhịp phim
```

## Plugin (IINA)
- File mở: `POST /session` (url, title); tự khởi chạy `~/.local/bin/voiceover-companion serve` nếu chưa chạy.
- Heartbeat `POST /state` (vị trí, pause, speed, sub-delay, track phụ đề); phản hồi `{speaking, osd[]}`.
- `speaking` -> giảm/khôi phục tiếng phim qua bộ lọc âm thanh mpv `@vo_duck` (`af-command`), không đụng thuộc tính `volume` nên IINA không hiện OSD âm lượng; không để kẹt ở mức giảm. `osd` -> hiển thị.
- Đóng file: `POST /stop`. Companion lỗi: một OSD, phim vẫn chạy.
- Phím: `Ctrl+Alt+v` bật/tắt, `Ctrl+Alt+[` / `]` chỉnh độ lệch +-50 ms.

## Companion
- Server bind trước, nạp engine ở thread nền (`/health` trả `engine: loading` rồi tên engine).
- Luồng phim: tên file -> (guessit) tên/năm/mùa/tập -> Cinemeta IMDB id -> addon OpenSubtitles (`vie`) -> chọn bản gần tên release nhất -> làm sạch -> lịch câu.
- Phụ đề IINA do người dùng chọn thay thế phụ đề tự tìm.
- Tạo giọng trước vị trí phát; seek -> ưu tiên câu sau vị trí mới. Câu chưa kịp: bỏ. Quá dài: tăng tốc tối đa 1.3x, rồi xếp hàng, trễ > 2 s thì bỏ.
- Bù trễ đầu ra thiết bị (CoreAudio) + độ lệch tay theo thiết bị (config.toml).
- Cache: `~/Library/Caches/VoiceOverStremio/`.

Chi tiết: `docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md`.
