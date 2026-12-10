# Roadmap (việc hoãn)

1. Phụ đề nhúng trong mkv (hiện chỉ đọc phụ đề VI tải về hoặc chọn trong IINA).
2. Continue Watching của Stremio không cập nhật khi xem bằng IINA.
3. Các hạn chế nhỏ đã biết: nhận nhầm phim từ tên file lạ (dùng dự phòng chọn phụ đề tay); endpoint OpenSubtitles/Cinemeta không chính thức có thể đổi; chưa kiểm bấm đúp .iinaplgz trong IINA (đã kiểm bước pack).
4. Hạn chế nhỏ còn lại sau review cuối:
   - Nếu PortAudio khởi tạo lại thất bại một lần, mất tiếng thuyết minh tới khi khởi động lại companion.
   - Khi không mở được thiết bị, companion khởi tạo lại PortAudio mỗi 2 s (có thể mất vài dòng log).
   - Phụ đề VI đã chọn sẵn trước khi phim mở không được dùng nếu tìm tự động thất bại (bỏ chọn rồi chọn lại để dùng).
   - Tiếng phim có thể to lại sớm hơn một chút (bằng độ trễ thiết bị, ~0.2 s với Bluetooth).
   - Chưa kiểm thực tế việc đổi loa ↔ AirPods giữa phim (mục f trong docs/manual-test.md).
