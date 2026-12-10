# Project overview / PDR

VoiceOver Stremio: nghe thuyết minh tiếng Việt (một giọng, VieNeu-TTS local) đọc phụ đề khi xem phim Stremio qua IINA trên Mac. Một người dùng, không phân phối.

## Mục tiêu
- Bấm Play trong Stremio -> vài giây sau có giọng đọc khớp phụ đề, không thao tác tay.
- Theo pause / seek / đổi tốc độ / `sub-delay`; giảm tiếng phim khi đọc.
- Dự phòng: người dùng chọn phụ đề trong IINA thì vẫn đọc.

## Ngoài phạm vi v1
Dịch phụ đề; thiết bị ngoài Mac; Stremio Web / player tích hợp; Continue Watching; nhiều giọng; phụ đề nhúng trong mkv.

## Không được xảy ra
Giọng trễ/lệch rõ; thêm nhiều bước mỗi phim; phim hỏng khi companion lỗi (phim luôn chạy, âm lượng không kẹt ở mức giảm).

## Mặc định
duck 0.30, tăng tốc tối đa 1.3, bỏ câu khi trễ > 2 s, tạo trước 90 s, `v3turbo` (RTF p95 0.38 trên M2 Max, xem `docs/tts-benchmark.md`). Dự phòng `say -v Linh` chỉ khi VieNeu không chạy được; câu chưa kịp tạo thì bỏ qua.

Chi tiết và lý do: `docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md`.
