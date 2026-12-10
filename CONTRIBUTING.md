# Contributing / Đóng góp

Thanks for helping. Issues and pull requests are welcome in English or Vietnamese.
Cảm ơn bạn đã đóng góp. Issue và pull request viết bằng tiếng Anh hay tiếng Việt đều được.

## Setup / Chuẩn bị

```bash
scripts/install.sh --dev          # companion + linked plugin / chương trình phụ + plugin liên kết
cd companion && uv sync           # dev environment / môi trường phát triển
```

## Before a pull request / Trước khi gửi pull request

```bash
cd companion && uv run pytest -q
node --test iina-plugin/test/lib.test.js iina-plugin/test/main.test.js
scripts/build-plugin.sh
```

- Add or update tests for behavior you change. / Thêm hoặc sửa test cho phần hành vi bạn thay đổi.
- Keep the plugin free of new host APIs unless needed; pure logic goes in `iina-plugin/VoiceOver.iinaplugin/lib.js`. / Logic thuần đặt trong `lib.js` để test được.
- If you touch timing, ducking or audio output, run the relevant items in [docs/manual-test.md](docs/manual-test.md) in real IINA. / Nếu sửa phần canh giờ, giảm tiếng hay phát âm thanh, hãy thử các mục liên quan trong `docs/manual-test.md` trên IINA thật.
- Use [Conventional Commits](https://www.conventionalcommits.org) (`feat:`, `fix:`, `docs:` …).

## Reporting bugs / Báo lỗi

Include macOS and IINA versions, the audio output (speakers, Bluetooth …), and the log from `voiceover-companion serve -v`. Remove file names or URLs you do not want public.
Ghi rõ phiên bản macOS, IINA, thiết bị âm thanh, và nhật ký từ `voiceover-companion serve -v`. Xoá tên file hay đường dẫn bạn không muốn công khai.
