# VoiceOver Stremio — Thiết kế

Ngày: 2026-12-10 · Trạng thái: chờ duyệt

## 1. Mục đích

Người dùng (một người, tự xem trên Mac M2 Max, 32 GB RAM; nghe lúc bằng loa ngoài, lúc bằng tai nghe Bluetooth) xem phim qua Stremio với phụ đề tiếng Việt từ addon OpenSubtitles. Muốn **nghe thuyết minh tiếng Việt** (một giọng đọc, kiểu thuyết minh TV Việt Nam) đọc theo phụ đề, thay vì phải đọc chữ.

Thành công = bấm Play trong Stremio → phim mở trong IINA → trong vài giây có giọng đọc tiếng Việt khớp thời gian với phụ đề, không cần thao tác tay với phim có tên file rõ ràng.

## 2. Mục tiêu / Ngoài phạm vi / Không được xảy ra

**Mục tiêu**
- Tự tìm và tải phụ đề tiếng Việt cho phim đang phát.
- Đọc phụ đề bằng VieNeu-TTS chạy local, khớp thời gian, theo cả tạm dừng / tua / đổi tốc độ / chỉnh lệch phụ đề.
- Giảm tiếng phim khi đang đọc.
- Dự phòng: người dùng tự chọn phụ đề trong IINA thì vẫn đọc được.

**Ngoài phạm vi (v1)**
- Dịch phụ đề (chỉ đọc phụ đề tiếng Việt có sẵn).
- Thiết bị khác ngoài Mac; trình phát tích hợp của Stremio; Stremio Web.
- Đồng bộ tiến độ xem (Continue Watching) về Stremio.
- Nhiều giọng theo nhân vật.
- Phụ đề nhúng sẵn trong file video (mkv) — người dùng xác nhận phim thường không kèm phụ đề tiếng Việt.
- Phân phối / thương mại.

**Không được xảy ra (dù về kỹ thuật vẫn "chạy")**
- Giọng đọc trễ / lệch rõ rệt so với hình — tệ hơn đọc chữ.
- Xem phim phiền hơn trước (phải làm nhiều bước mỗi phim).
- Hỏng / treo phim khi chương trình phụ lỗi: phim phải luôn xem được bình thường.

## 3. Ràng buộc (đã xác minh)

- **Stremio không gửi phụ đề sang trình phát ngoài.** Người dùng đã test: mở bằng IINA chỉ nhận link phim. IINA cũng không biết mã IMDB, chỉ biết URL / tên file (tên torrent thường dạng `The.Office.S02E03.1080p.WEB...`).
- **Plugin IINA không tự phát được luồng âm thanh thứ hai** song song với phim → cần chương trình phụ phát âm thanh.
- **VieNeu-TTS** (`pip install vieneu`, bản 3.8.7, Apache-2.0, Python ≥3.10): model v3-Turbo, 48 kHz, 25 giọng có sẵn (Bắc/Trung/Nam), có server tương thích OpenAI `POST /v1/audio/speech`. Trên Mac chỉ chạy CPU (không Metal/MPS). README đo trên CPU Intel: RTF ≈ 0.55–0.62 (fp32). Chưa có số đo trên Mac. int8 cần CPU có VNNI → không dùng trên Apple Silicon.
- IINA ≥ 1.4 (có hệ thống plugin JavaScript).

## 4. Các cách đã cân nhắc

**Nơi chạy**
| Cách | Đánh đổi | Kết quả |
|---|---|---|
| Trộn tiếng ở server, phát mọi thiết bị | Cần server mạnh luôn bật | Loại: chỉ xem trên Mac |
| Stremio Web + tiện ích Chrome | Ở lại giao diện Stremio; dễ vỡ khi Stremio đổi giao diện | Loại |
| **Stremio → trình phát ngoài (IINA) + script** | Đồng bộ chính xác, ổn định; phim ở cửa sổ khác | **Chọn** |

**Giọng đọc**: giọng Linh của macOS (miễn phí, máy) · giọng Edge (tự nhiên, không chính thức) · dịch vụ trả phí · **VieNeu-TTS local (chọn)** — miễn phí, offline, giọng tự nhiên. Giọng Linh (`say -v Linh`) làm dự phòng.

**Nguồn phụ đề**
| Cách | Đánh đổi | Kết quả |
|---|---|---|
| A. Tìm phụ đề online có sẵn trong IINA | Ít code; mỗi phim thao tác tay | **Dự phòng** |
| B. Tự nhận dạng phim từ tên file → tải từ addon OpenSubtitles của Stremio | Tự động; có thể nhận nhầm | **Chính** |
| C. Addon Stremio local bọc stream để truyền IMDB id | Chính xác nhất; phức tạp, can thiệp addon khác | Loại |

**Cấu trúc**
| Cách | Đánh đổi | Kết quả |
|---|---|---|
| **1. Plugin IINA (JS) + chương trình phụ Python** | Dùng IINA đã quen; API plugin IINA còn mới | **Chọn** |
| 2. mpv + script Lua + chương trình phụ Python | Script mpv trưởng thành; mpv gần như không giao diện | Phương án lùi nếu plugin IINA thiếu tính năng |
| 3. Trộn sẵn track thuyết minh rồi gắn vào phim | Phải chờ tạo xong cả phim; tua phức tạp | Loại |

## 5. Kiến trúc

```
Stremio ──(URL phim)──► IINA
                          │  plugin JS
                          │   • báo: file mở, vị trí, pause/seek/speed, sub-delay, track phụ đề đang chọn
                          │   • nhận: đang đọc? → giảm/khôi phục âm lượng phim; thông báo OSD
                          ▼  HTTP 127.0.0.1
                 Chương trình phụ (Python)
                   • nhận dạng phim từ tên file
                   • tải phụ đề VI (addon OpenSubtitles Stremio)
                   • làm sạch & lập lịch câu
                   • tạo giọng trước (VieNeu, dự phòng `say`)
                   • phát ra loa đúng thời điểm
                   • cache
```

### 5.1 Plugin IINA
- Khi file mở: gửi URL + tên file / media title cho chương trình phụ. Khởi chạy chương trình phụ nếu chưa chạy (*đề xuất*; builder có thể đổi sang LaunchAgent nếu plugin không exec được ổn định).
- Gửi sự kiện: pause/resume, seek, đổi tốc độ, đổi `sub-delay`, đổi track phụ đề (kèm đường dẫn file phụ đề ngoài nếu có), đóng file.
- Nhịp tim định kỳ (vị trí phát) để chương trình phụ chỉnh lệch đồng hồ. Tần suất do builder chọn (gợi ý ~250 ms).
- Giảm âm lượng phim xuống ~30% khi chương trình phụ báo đang đọc, trả về mức cũ khi xong (chuyển mượt, không giật).
- Hiển thị OSD: "Đang tìm phụ đề tiếng Việt…", "Đã tải: <tên>", "Không tìm thấy — chọn phụ đề trong IINA", lỗi chương trình phụ.
- Phím tắt bật/tắt thuyết minh.
- Nếu chương trình phụ không phản hồi: phim vẫn chạy bình thường, chỉ báo OSD một lần.

### 5.2 Chương trình phụ (Python)
**Lấy tên file**: URL từ addon debrid/HTTP thường có tên file. Torrent phát qua streaming server local của Stremio có dạng `http://127.0.0.1:11470/<infohash>/<fileIdx>` — không có tên file → hỏi streaming server (thông tin/stats của torrent theo infohash) để lấy tên file thật. Builder xác minh endpoint này ngay đầu (*quyết định của người viết*).

**Nhận dạng phim**: phân tích tên file (vd. thư viện `guessit`) → tên, năm, mùa/tập. Tra IMDB id qua catalog tìm kiếm Cinemeta của Stremio. Với phim bộ, đối chiếu mùa/tập.

**Tải phụ đề**: gọi addon OpenSubtitles v3 của Stremio (endpoint `subtitles/{type}/{id}.json`, miễn phí, không cần key) → lọc tiếng Việt → chọn bản tốt nhất theo tên bản phát hành giống tên file nhất (nhóm phát hành, nguồn, độ phân giải). Đã xác minh 2026-12-10: lang tiếng Việt = `vie`; tham số `videoHash` không lọc kết quả nên không dùng hash. Xử lý encoding (UTF-8, Windows-1258/CP1252 cũ) và định dạng SRT/VTT/ASS.

**Dự phòng A**: khi plugin báo người dùng chọn track phụ đề ngoài khác trong IINA → chương trình phụ chuyển sang đọc file đó.

**Làm sạch câu**: bỏ thẻ định dạng (`<i>`, `{\an8}`…), dòng ♪ lời bài hát, chú thích kiểu [tiếng nhạc] / (cười), tên người nói dạng `TÊN:`; gộp nhiều dòng của một câu phụ đề; bỏ câu rỗng sau khi làm sạch.

**Tạo giọng trước**: luôn đi trước vị trí phát ~1–2 phút; sau seek thì ưu tiên các câu ngay sau vị trí mới. Một giọng cho cả phim (chọn trong cài đặt). Nếu VieNeu không sẵn sàng / lỗi → dùng `say -v Linh`.

**Câu chưa tạo kịp** (ngay sau Play, sau seek): bỏ qua câu đó, không đọc, không dùng giọng dự phòng (*người dùng chọn*). Giọng `say` chỉ dùng khi VieNeu không chạy được.

**Khớp độ dài**: nếu câu đọc dài hơn khoảng thời gian tới câu kế tiếp → tăng tốc giữ cao độ tối đa ~1.3×. Vẫn không vừa → cho lấn sang câu sau (xếp hàng). Nếu trễ so với phim > 2 giây → bỏ câu để bắt kịp.

**Phát**: lập lịch mỗi câu theo thời điểm bắt đầu phụ đề + `sub-delay`, dựa trên vị trí phim do plugin báo. Pause → dừng giọng; seek → hủy hàng đợi, nhảy theo; đổi tốc độ phim → giọng đổi tốc độ tương ứng (giữ cao độ).

**Độ trễ thiết bị âm thanh**: người dùng chuyển qua lại loa ngoài ↔ tai nghe Bluetooth. Bluetooth trễ ~150–300 ms. Chương trình phụ đọc độ trễ đầu ra của thiết bị hiện tại (CoreAudio) và phát sớm hơn tương ứng; theo dõi khi đổi thiết bị giữa phim. Thêm độ lệch chỉnh tay theo từng thiết bị (lưu trong cấu hình) và phím tắt tăng/giảm độ lệch khi đang xem (*quyết định của người viết*).

**Cache**: lưu âm thanh đã tạo theo (phụ đề, giọng, câu) để xem lại không tạo lại. Vị trí, định dạng nén, giới hạn dung lượng do builder chọn.

**Cài đặt**: một file cấu hình: giọng, mức giảm tiếng phim, tốc độ tối đa, ngưỡng bỏ câu, cổng, phím tắt.

## 6. Hành vi người dùng (đã thống nhất)

1. Bấm Play trong Stremio → phim mở trong IINA, OSD báo đang tìm phụ đề → báo đã tải.
2. Giọng đọc khớp phụ đề; tiếng phim giảm khi đọc.
3. Phụ đề vẫn hiện trên màn hình.
4. Pause / tua / đổi tốc độ / chỉnh lệch phụ đề → giọng theo đúng.
5. Không tìm được → OSD báo, người dùng chọn phụ đề trong IINA, giọng tự chạy.
6. Phím tắt bật/tắt.

## 7. Công nghệ

- Chương trình phụ: Python ≥3.10, quản lý bằng `uv`; `vieneu` (v3-Turbo, CPU fp32) dùng trực tiếp làm thư viện trong cùng tiến trình (*đề xuất*; builder có thể dùng server OpenAI-compatible của VieNeu nếu tách tiến trình có lợi). Server HTTP nhỏ chỉ nghe 127.0.0.1.
- Plugin IINA: JavaScript theo API plugin IINA.
- Thư viện cụ thể (HTTP server, phát âm thanh, time-stretch, parse phụ đề) do builder chọn.

## 8. Rủi ro

- **Tốc độ VieNeu trên M2 Max chưa đo.** Người dùng chọn không làm thử trước. Việc đầu tiên khi build nên là đo RTF trên máy; nếu chậm hơn thời gian thực, cân nhắc v3-Nano (24 kHz, nhanh hơn, chất lượng thấp hơn).
- **API plugin IINA** có thể thiếu thứ cần (exec, HTTP, điều khiển volume, sự kiện track phụ đề). Xác minh sớm; thiếu thì lùi sang cách 2 (mpv + Lua), giữ nguyên chương trình phụ.
- **Nhận nhầm phim** từ tên file lạ → có dự phòng A.
- **Endpoint addon OpenSubtitles / Cinemeta** không chính thức, có thể đổi.
- Phụ đề lệch thời gian với bản phim → người dùng chỉnh `sub-delay` trong IINA, giọng theo.

## 9. Quyết định của người viết (người dùng chưa xác nhận)

- Plugin tự khởi chạy chương trình phụ.
- Các con số mặc định: giảm tiếng phim còn ~30%, tăng tốc tối đa 1.3×, bỏ câu khi trễ > 2 s, tạo trước 1–2 phút.
- VieNeu chạy trong cùng tiến trình Python.
- Mặc định dùng v3-Turbo; nếu đo trên M2 Max chậm hơn thời gian thực thì chuyển sang v3-Nano (người dùng chưa trả lời câu hỏi về Nano).
- Bù độ trễ Bluetooth tự động + độ lệch chỉnh tay theo thiết bị.

## 10. Để builder quyết

Giao thức chi tiết plugin ↔ chương trình phụ, nhịp tim, cấu trúc mã, thư viện, định dạng cache, cách đóng gói / cài đặt, chiến lược test.
