# Hướng dẫn cài đặt cho người mới

[English](install-guide.md) · **Tiếng Việt**

Hướng dẫn này dành cho người chưa quen dùng Terminal. Làm lần lượt từ trên xuống, mỗi bước chỉ cần làm một lần. Tổng cộng mất khoảng 20–30 phút, phần lớn là chờ tải.

Xong hướng dẫn này, mỗi khi bạn bấm Play một phim trong Stremio, phim sẽ mở bằng IINA, phụ đề tiếng Việt tự hiện lên và có giọng đọc thuyết minh.

## Bạn cần có

- Máy Mac dùng chip Apple (M1, M2, M3, M4…). Kiểm tra:  → About This Mac (Giới thiệu về máy Mac). Dòng "Chip" phải ghi "Apple M…".
- Kết nối Internet (để tải chương trình và giọng đọc).
- Quyền quản trị máy (biết mật khẩu đăng nhập Mac).

## Bước 1. Mở Terminal

Terminal là nơi gõ lệnh cho máy.

1. Bấm `Cmd + Space`, gõ `Terminal`, bấm `Enter`.
2. Một cửa sổ chữ hiện ra. Ở các bước dưới, khi thấy một khung lệnh, bạn **copy nguyên khung**, **dán vào Terminal** (`Cmd + V`) rồi bấm `Enter`.

Khi Terminal hỏi mật khẩu (`Password:`), gõ mật khẩu đăng nhập Mac rồi bấm `Enter`. Lúc gõ sẽ **không hiện ký tự nào**, đó là bình thường.

## Bước 2. Cài Homebrew

Homebrew giúp cài các công cụ còn lại chỉ bằng một lệnh. Nếu máy đã có Homebrew (gõ `brew --version` thấy hiện số phiên bản), bỏ qua bước này.

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Làm theo chữ hiện trên màn hình (bấm `Enter` để đồng ý, nhập mật khẩu). Khi cài xong, Homebrew in ra mục **Next steps** với 2–3 dòng lệnh bắt đầu bằng `echo` và `eval`. **Hãy copy và chạy đúng những dòng đó**, rồi đóng Terminal và mở lại.

Kiểm tra:

```bash
brew --version
```

Thấy dòng `Homebrew 4…` là được.

## Bước 3. Cài IINA, Stremio và công cụ cần thiết

```bash
brew install --cask iina stremio
brew install uv node git
```

- **IINA**: trình xem phim.
- **Stremio**: ứng dụng tìm và phát phim.
- **uv**, **node**, **git**: công cụ để cài VoiceOver Stremio.

Nếu bạn đã cài IINA hoặc Stremio từ trước thì Homebrew sẽ báo đã có, cứ để vậy.

## Bước 4. Chuẩn bị Stremio

1. Mở **Stremio**, đăng nhập (hoặc tạo tài khoản miễn phí).
2. Cài addon phụ đề: vào **Addons**, tìm `OpenSubtitles`, bấm **Install**. Nếu đã thấy addon này trong mục đã cài thì bỏ qua.
3. Chọn IINA làm trình phát: vào **Settings** (bánh răng) → **Player** → mục **External player** (hoặc "Play in external player") → chọn **IINA**.

## Bước 5. Tải và cài VoiceOver Stremio

> **Cách nhanh:** một lệnh làm thay Bước 3 và phần còn lại của Bước 5 (vẫn cần Homebrew ở Bước 2 và chỉnh Stremio ở Bước 4):
> ```bash
> curl -fsSL https://raw.githubusercontent.com/tvpsoft/VoiceOverStremio/main/scripts/bootstrap.sh | bash
> ```
> Nếu dùng lệnh này, bỏ qua phần còn lại của Bước 5 và chuyển sang Bước 6.

```bash
cd ~
git clone https://github.com/tvpsoft/VoiceOverStremio.git
cd VoiceOverStremio
bash scripts/install.sh
```

Lệnh này tải dự án về thư mục `VoiceOverStremio` trong thư mục nhà của bạn, cài chương trình phụ và tạo file plugin cho IINA. Mất vài phút. Khi xong, bạn thấy chữ **Xong.** cùng một dòng `Đã tạo: …/VoiceOver.iinaplugin-….iinaplgz`.

> Nếu máy hiện hộp thoại đòi cài "command line developer tools" khi chạy `git`, bấm **Install**, chờ xong rồi chạy lại khung lệnh trên.

## Bước 6. Cài plugin vào IINA

```bash
open ~/VoiceOverStremio/build/VoiceOver.iinaplugin-*.iinaplgz
```

1. IINA mở ra và hỏi có cài plugin không: bấm **Install** (Cài). Nếu IINA hỏi cấp quyền (hiện thông báo, kết nối mạng, đọc file), hãy đồng ý.
2. Vào menu **IINA → Settings… → Plugins**. Trong danh sách phải có **VoiceOver Stremio** và **ô bật phải được tích**. Nếu chưa tích, hãy tích vào.
3. Thoát hẳn IINA (`Cmd + Q`).

## Bước 7. Xem thử

1. Mở Stremio, chọn một phim hoặc tập phim có phụ đề tiếng Việt, bấm **Play**.
2. Phim mở bằng IINA. Ở góc màn hình lần lượt hiện:
   - `Đang tìm phụ đề tiếng Việt…`
   - `Đã tải phụ đề: <tên file phụ đề>`
3. Phụ đề tiếng Việt hiện trên phim và giọng thuyết minh bắt đầu đọc. Khi giọng đọc nói, tiếng phim tự nhỏ đi.

**Lần đầu tiên** sẽ chậm hơn: chương trình phải tải giọng đọc VieNeu từ Internet, có thể mất vài phút. Những câu thoại trong lúc đó sẽ không được đọc. Từ lần sau, giọng đọc nạp trong vài giây.

## Bước 8 (tuỳ chọn). YouTube trên Chrome hoặc Firefox

Trên Chrome: mở `chrome://extensions`, bật **Developer mode** (góc trên bên phải), bấm **Load unpacked** và chọn thư mục `VoiceOverStremio/browser-extension/src` trong thư mục người dùng của bạn. Sau đó mở một video YouTube bất kỳ: góc video hiện thông báo đang dùng phụ đề nào, và giọng thuyết minh bắt đầu. Firefox: xem README.

Nếu video không có tiếng: mở **Details** của tiện ích, mục **Site access**, bật cả hai công tắc `youtube.com` và `127.0.0.1`, bấm ↻ rồi tải lại trang YouTube.

## Dùng hằng ngày

Bạn không cần mở Terminal nữa. Chỉ việc bấm Play trong Stremio như bình thường; plugin tự bật chương trình đọc.

Trên thanh menu (góc trên bên phải màn hình) có biểu tượng sóng âm của **VoiceOver Stremio**. Bấm vào để xem trạng thái, bật/tắt thuyết minh, đổi giọng đọc hoặc thoát. Nên bật **Mở cùng máy Mac** trong menu đó để app tự chạy mỗi khi mở máy.

| Phím | Tác dụng |
|---|---|
| `Ctrl + Option + V` | Bật/tắt thuyết minh |
| `Ctrl + Option + [` | Giọng đọc sớm hơn một chút |
| `Ctrl + Option + ]` | Giọng đọc muộn hơn một chút |

**Đổi giọng đọc:** IINA → Settings… → Plugins → chọn **VoiceOver Stremio** → thẻ **Preferences** → chọn giọng trong danh sách (25 giọng nam/nữ, Bắc/Trung/Nam). Các câu sắp đọc sẽ dùng giọng mới ngay, góc màn hình hiện `Giọng đọc: <tên>`.

Dùng tai nghe Bluetooth (AirPods, Galaxy Buds…) thì giọng đọc thường bị trễ hơn chữ. Bấm `Ctrl + Option + [` vài lần cho tới khi khớp. Máy nhớ mức chỉnh riêng cho từng tai nghe, loa.

## Khi gặp sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Không thấy thông báo gì ở góc màn hình | Kiểm tra lại Bước 6 mục 2: plugin phải được bật. Thoát IINA bằng `Cmd + Q` rồi mở lại phim. |
| `Không kết nối được chương trình thuyết minh` | Chạy lại `bash ~/VoiceOverStremio/scripts/install.sh`, thoát IINA (`Cmd + Q`) rồi mở lại phim. |
| `Không tìm thấy phụ đề tiếng Việt — hãy chọn phụ đề trong IINA` | Phim này chưa có phụ đề tiếng Việt trên OpenSubtitles. Trong IINA chọn **Subtitles → Find Online Subtitles** hoặc **Load External Subtitle…** để nạp phụ đề tiếng Việt; giọng đọc sẽ tự đọc theo. |
| Có phụ đề nhưng không có tiếng đọc | Chờ thêm (lần đầu phải tải giọng đọc). Kiểm tra âm lượng máy và loa/tai nghe đang chọn. |
| Giọng đọc lệch so với chữ | Dùng `Ctrl + Option + [` hoặc `]` để chỉnh. |

Vẫn không được? Bấm biểu tượng trên thanh menu → **Mở nhật ký**, mở lại phim và xem chữ hiện ra. Bạn có thể [mở một issue](https://github.com/tvpsoft/VoiceOverStremio/issues/new/choose) và dán phần chữ đó vào (xoá những gì bạn không muốn công khai).

## Cập nhật lên bản mới

```bash
cd ~/VoiceOverStremio
git pull
bash scripts/install.sh
open build/VoiceOver.iinaplugin-*.iinaplgz
```

Sau đó thoát IINA (`Cmd + Q`) và mở lại.

## Gỡ cài đặt

1. Bấm biểu tượng trên thanh menu → **Thoát**.
2. IINA → Settings… → Plugins → chọn **VoiceOver Stremio** → **Uninstall**.
3. Chạy:

```bash
uv tool uninstall voiceover
rm -rf ~/VoiceOverStremio ~/Library/Caches/VoiceOverStremio ~/.config/voiceover-stremio ~/Library/Logs/VoiceOverStremio
rm -rf "/Applications/VoiceOver Stremio.app" ~/Library/LaunchAgents/com.tvpsoft.voiceover-stremio.plist
```
