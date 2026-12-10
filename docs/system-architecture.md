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

## App Android (`android-app/`)

Chạy trên điện thoại, không cần companion:

- `PlayerWatcher`: một NotificationListenerService. Nó đọc MediaSession của Stremio (`com.stremio.one`): trạng thái, vị trí, tốc độ, tên phim/tập.
- `Hub` / `Engine`: điều phối mọi thứ.
  - Nhận ra phim theo hai cách. Cách đầu: `StremioServer` đọc `127.0.0.1:11470` để lấy tên tệp đang phát, `guessMedia` đoán phim từ tên tệp, rồi `Cinemeta` tra ra mã phim. Nếu không có tệp nào khớp, `Cinemeta.lookupByTitle` tra theo tên phim và tên tập.
  - `Subtitles` tải phụ đề tiếng Việt từ OpenSubtitles v3 và chọn bản khớp nhất. Các phần đọc, lọc và xếp hạng phụ đề được chuyển từ mã Python của companion.
  - `Planner` (cũng chuyển từ companion) quyết định đọc hay bỏ từng câu.
- `Speaker`: dùng TextToSpeech vi-VN để tạo trước 3 câu thành tệp, nhờ đó biết độ dài từng câu. Câu nào quá dài thì tạo lại với tốc độ nhanh hơn, tối đa ×1.3. Khi đọc, app xin `AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK` để Android hạ tiếng phim.
- `VoiceOverService`: dịch vụ nền loại mediaPlayback, có thông báo và nút tạm dừng. Android chỉ cho xin hạ tiếng phim khi app đang có dịch vụ nền như vậy.

## Companion
- Server bind trước, nạp engine ở thread nền (`/health` trả `engine: loading` rồi tên engine).
- Luồng phim: tên file -> (guessit) tên/năm/mùa/tập -> Cinemeta IMDB id -> addon OpenSubtitles (`vie`) -> chọn bản gần tên release nhất -> làm sạch -> lịch câu.
- Phụ đề IINA do người dùng chọn thay thế phụ đề tự tìm.
- Tạo giọng trước vị trí phát; seek -> ưu tiên câu sau vị trí mới. Câu chưa kịp: bỏ. Quá dài: tăng tốc tối đa 1.3x, rồi xếp hàng, trễ > 2 s thì bỏ.
- Bù trễ đầu ra thiết bị (CoreAudio) + độ lệch tay theo thiết bị (config.toml).
- Cache: `~/Library/Caches/VoiceOverStremio/`.

Chi tiết: `docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md`.
