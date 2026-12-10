<p align="center">
  <img src="docs/images/icon.png" width="128" alt="Biểu tượng VoiceOver Stremio">
</p>

<h1 align="center">VoiceOver Stremio</h1>

<p align="center">
  Thuyết minh tiếng Việt cho phim Stremio xem bằng IINA, đọc ngay trên máy Mac.<br>
  <a href="https://github.com/tvpsoft/VoiceOverStremio/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/tvpsoft/VoiceOverStremio"></a>
  <img alt="macOS Apple silicon" src="https://img.shields.io/badge/macOS-Apple%20silicon-black?logo=apple">
  <a href="LICENSE"><img alt="Giấy phép MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>

<p align="center"><a href="README.md">English</a> · <b>Tiếng Việt</b></p>

VoiceOver Stremio đọc phụ đề tiếng Việt thành tiếng thuyết minh khi bạn xem phim Stremio bằng [IINA](https://iina.io) trên Mac. Giọng đọc do [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) tạo ngay trên máy bạn; không gửi gì lên dịch vụ đọc trên mạng.

- Tự tìm phụ đề tiếng Việt cho phim, qua addon OpenSubtitles mà Stremio dùng.
- Hiện phụ đề đó trong IINA và đọc khớp theo phim.
- Giảm tiếng phim khi giọng đọc nói rồi trả lại như cũ; thanh âm lượng của IINA không bị đụng tới.
- Câu nào chưa kịp tạo giọng thì bỏ qua, để giọng không bị lệch dần so với phim.
- Chương trình phụ có lỗi thì phim vẫn chạy bình thường.

> Đây là dự án cá nhân, độc lập; không liên kết với Stremio, IINA, OpenSubtitles hay VieNeu-TTS.

## Cài nhanh

Trên máy Mac chip Apple đã có [Homebrew](https://brew.sh), dán lệnh này vào Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/tvpsoft/VoiceOverStremio/main/scripts/bootstrap.sh | bash
```

Lệnh này cài những thứ còn thiếu (uv, Node.js, git, IINA, Stremio), tải dự án về `~/VoiceOverStremio`, cài chương trình đọc và app **VoiceOver Stremio** trên thanh menu, rồi mở plugin IINA để bạn bấm cài. Chạy lại đúng lệnh này để cập nhật.

Chưa dùng Terminal bao giờ? Xem **[hướng dẫn cài đặt từng bước cho người mới](docs/install-guide.vi.md)**. Riêng plugin IINA cũng có trên [trang Releases](https://github.com/tvpsoft/VoiceOverStremio/releases/latest), nhưng cần cài chương trình đọc bằng lệnh trên.

## Cách hoạt động

<p align="center"><img src="docs/images/architecture.svg" width="760" alt="Stremio mở phim bằng IINA; plugin IINA báo vị trí phát cho app VoiceOver Stremio, app tải phụ đề tiếng Việt từ OpenSubtitles, tạo giọng bằng VieNeu-TTS và phát ra loa hoặc tai nghe"></p>

Dự án có hai phần:

- **Plugin IINA** (`iina-plugin/`). Báo cho chương trình phụ biết phim nào đang phát và đang ở đâu. Plugin cũng nạp track phụ đề và giảm tiếng phim khi giọng đọc nói.
- **Chương trình phụ** (`companion/`, Python, chạy trên máy). Nhận diện phim, tải phụ đề, tạo và lưu sẵn giọng đọc, rồi phát ra thiết bị âm thanh đang dùng.

Chi tiết xem [docs/system-architecture.md](docs/system-architecture.md).

## Yêu cầu

- macOS trên chip Apple Silicon (đã làm và thử trên M2 Max)
- [IINA](https://iina.io) bản 1.4 trở lên
- [Stremio](https://www.stremio.com) đã cài addon OpenSubtitles và chọn IINA làm trình phát ngoài: Stremio → Settings → Player → External player → IINA
- [uv](https://docs.astral.sh/uv/) (`brew install uv`)
- Node.js, để build plugin và chạy test

## Cài từ mã nguồn

Đây là các bước lệnh cài nhanh làm thay bạn.

```bash
git clone https://github.com/tvpsoft/VoiceOverStremio.git
cd VoiceOverStremio
scripts/install.sh
```

Script cài chương trình phụ thành `~/.local/bin/voiceover-companion` và tạo file plugin `build/VoiceOver.iinaplugin-<phiên bản>.iinaplgz`.

1. Bấm đúp file `.iinaplgz` để cài plugin vào IINA.
2. Vào IINA → Settings → Plugins, kiểm tra **VoiceOver Stremio** đã được bật.
3. Khởi động lại IINA.

Khi phát triển, dùng `scripts/install.sh --dev` để liên kết thẳng plugin thay vì đóng gói.

Lần đầu chạy, chương trình phụ tải model VieNeu về (khoảng 30 giây).

## Cách dùng

1. Bấm Play trong Stremio, phim mở bằng IINA.
2. Plugin tự bật chương trình phụ nếu nó chưa chạy.
3. Góc màn hình báo đang tìm phụ đề, rồi báo "Đã tải phụ đề: …" khi tải xong.
4. Track phụ đề tiếng Việt hiện lên và giọng thuyết minh bắt đầu đọc.

| Phím | Tác dụng |
|---|---|
| `Ctrl+Alt+V` | Bật/tắt thuyết minh |
| `Ctrl+Alt+[` | Giọng đọc sớm hơn 50 ms |
| `Ctrl+Alt+]` | Giọng đọc muộn hơn 50 ms |

Độ lệch được lưu riêng cho từng thiết bị âm thanh, nên loa ngoài và tai nghe Bluetooth giữ mức riêng của chúng. Phím chỉnh độ trễ phụ đề sẵn có của IINA dời cả chữ lẫn giọng đọc.

### App trên thanh menu

`scripts/install.sh` còn tạo **VoiceOver Stremio.app** (trong `/Applications`) và mở nó. App chạy chương trình phụ ngầm, có biểu tượng trên thanh menu của Mac, nên không cần mở Terminal. Khi bạn phát phim, plugin cũng tự mở app nếu nó chưa chạy.

<p align="center"><img src="docs/images/menu.svg" width="420" alt="Menu của biểu tượng VoiceOver Stremio trên thanh menu"></p>

Biểu tượng cho biết trạng thái: đồng hồ cát khi đang nạp giọng đọc, sóng âm khi sẵn sàng (tô đặc khi đang đọc), loa gạch chéo khi tắt thuyết minh, tam giác cảnh báo khi có lỗi. Nhật ký nằm ở `~/Library/Logs/VoiceOverStremio/companion.log`.

Muốn chạy chương trình phụ trong Terminal thay cho app (thoát app trước):

```bash
voiceover-companion serve -v
```

## Cấu hình

**Giọng đọc:** IINA → Settings → Plugins → VoiceOver Stremio → **Preferences** có danh sách 25 giọng VieNeu. Chọn giọng mới thì các câu sắp đọc dùng giọng đó ngay, không cần mở lại phim.

File cấu hình không bắt buộc: `~/.config/voiceover-stremio/config.toml`. Khoá nào không có thì dùng giá trị mặc định.

| Khoá | Mặc định | Ý nghĩa |
|---|---|---|
| `voice` | `"Hải Đăng"` | Giọng VieNeu mặc định (lựa chọn giọng trong plugin sẽ thay thế) |
| `tts_model` | `"v3turbo"` | `"v3turbo"`, hoặc `"v3nano"` (nhẹ hơn, cho máy yếu) |
| `duck_ratio` | `0.30` | Mức tiếng phim khi giọng đọc nói (0 đến 1) |
| `max_speedup` | `1.3` | Mức tăng tốc giọng đọc tối đa để vừa khoảng trống |
| `max_lag_s` | `2.0` | Bỏ câu nếu giọng đọc phải bắt đầu trễ hơn mức này (giây) |
| `lookahead_s` | `90.0` | Tạo giọng trước bao nhiêu giây |
| `port` | `47811` | Cổng của chương trình phụ, chỉ trên 127.0.0.1 |
| `cache_dir` | `~/Library/Caches/VoiceOverStremio` | Nơi lưu sẵn giọng đọc và phụ đề |
| `[device_offsets_ms]` | `{}` | Độ lệch theo từng thiết bị âm thanh, do phím chỉnh tự ghi |

## Xử lý sự cố

- **Không tìm thấy phụ đề.** Tự nạp phụ đề tiếng Việt trong IINA (Subtitles → Load / Online), giọng đọc sẽ đọc theo.
- **Không có tiếng đọc.** Xem biểu tượng trên thanh menu: đồng hồ cát là model đang nạp, tam giác cảnh báo là có lỗi (menu → Mở nhật ký để xem). Không dùng app thì chạy `voiceover-companion serve -v` và xem nhật ký.
- **Không có gì xảy ra.** Kiểm tra plugin đã bật trong IINA → Settings → Plugins.
- **Tai nghe Bluetooth bị lệch.** Chỉnh bằng `Ctrl+Alt+[` / `Ctrl+Alt+]`.
- **Cổng đã bị dùng.** Đổi `port` trong file cấu hình và trong tuỳ chọn `port` của plugin.
- **Xoá dữ liệu lưu sẵn.** `rm -rf ~/Library/Caches/VoiceOverStremio` (khoảng 50–100 MB mỗi phim; tự tạo lại khi xem).

## Giới hạn

- Mỗi lúc chỉ dùng được một cửa sổ IINA: hai cửa sổ dùng chung một phiên của chương trình phụ.
- Chỉ đọc phụ đề tiếng Việt, không dịch.
- Xem thêm trong [docs/project-roadmap.md](docs/project-roadmap.md).

## Phát triển

```bash
cd companion && uv run pytest -q
node --test iina-plugin/test/lib.test.js iina-plugin/test/main.test.js
scripts/build-plugin.sh
```

- Thiết kế: [docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md](docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md)
- Sơ đồ mã nguồn: [docs/codebase-summary.md](docs/codebase-summary.md)
- Danh sách thử tay: [docs/manual-test.md](docs/manual-test.md)

Mọi đóng góp đều được hoan nghênh, xem [CONTRIBUTING.md](CONTRIBUTING.md).

## Giấy phép

[MIT](LICENSE). Các thành phần bên thứ ba giữ giấy phép riêng của chúng:

- Mã nguồn VieNeu-TTS dùng giấy phép Apache-2.0. Model được tải từ dự án gốc khi chương trình phụ chạy lần đầu và tuân theo giấy phép riêng của model.
- Phụ đề đến từ OpenSubtitles và người đăng; hãy tuân theo điều khoản sử dụng của họ.
