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

## Tiện ích trình duyệt (YouTube)

`browser-extension/src`, Manifest V3, chung cho Chrome và Firefox ≥128.
- `page.js` (world MAIN, document_start): móc `XMLHttpRequest.open`/`fetch` để nhớ URL `/api/timedtext` trình phát YouTube gọi (có token `pot`); chọn track bằng `lib.pickTrack` (vi người dịch → vi tự động → bản dịch `tlang=vi` của track người làm, ưu tiên en → track asr dịch); gọi `player.setOption("captions","track",…)` để trình phát tự tải phụ đề (và hiện tiếng Việt trên video), rồi tải lại URL đó với `lang/kind/tlang` mới, `fmt=json3` → cues. Bỏ qua lúc `ad-showing`. Theo dõi `yt-navigate-finish` cho điều hướng SPA.
- `content.js` (isolated): nhận cues qua `postMessage`, gửi `/session {url,title,cues,source}`, rồi `/state` mỗi 250 ms (quảng cáo ⇒ `paused:true`, giữ vị trí cũ). Giảm tiếng bằng Web Audio `GainNode` (dự phòng: `video.volume`). Thông báo `osd` hiện góc video.
- `background.js`: chỉ nó gọi `http://127.0.0.1:47811` (host permission). Một tab giữ phiên; tab khác bấm phát ⇒ `needSession` ⇒ giành phiên. Đóng tab ⇒ `/stop`.
- Server: `/session` có `cues` ⇒ `Session.start_with_cues` (không tìm OpenSubtitles); `/session` bắt buộc `Content-Type: application/json` để trang web lạ không gửi chữ vào đọc được.

## Companion
- Server bind trước, nạp engine ở thread nền (`/health` trả `engine: loading` rồi tên engine).
- Luồng phim: tên file -> (guessit) tên/năm/mùa/tập -> Cinemeta IMDB id -> addon OpenSubtitles (`vie`) -> chọn bản gần tên release nhất -> làm sạch -> lịch câu.
- Phụ đề IINA do người dùng chọn thay thế phụ đề tự tìm.
- Tạo giọng trước vị trí phát; seek -> ưu tiên câu sau vị trí mới. Câu chưa kịp: bỏ. Quá dài: tăng tốc tối đa 1.3x, rồi xếp hàng, trễ > 2 s thì bỏ.
- Bù trễ đầu ra thiết bị (CoreAudio) + độ lệch tay theo thiết bị (config.toml).
- Cache: `~/Library/Caches/VoiceOverStremio/`.

Chi tiết: `docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md`.
