# Codebase summary

```
companion/            Python 3.12 (uv), package `voiceover` (src layout)
  src/voiceover/
    __main__.py       `voiceover-companion serve`: bind port, nạp engine nền, chạy loop
    config.py         Config + config.toml, lưu độ lệch theo thiết bị
    server.py         HTTP 127.0.0.1 (/health, /session, /state, /stop)
    session.py        Điều phối 1 phim: nhận dạng, phụ đề, lập lịch, OSD
    identify/         tên file -> tên/năm/mùa/tập, hỏi streaming server Stremio, Cinemeta
    subs/             fetch (addon OpenSubtitles), parse (SRT/VTT/ASS), clean
    planner.py        lịch câu theo vị trí phát, skip khi trễ
    generator.py      tạo giọng trước (lookahead) + cache.py
    tts/              engine (VieNeu / `say` dự phòng), fit (time-stretch)
    audio_out.py      phát ra loa, bù trễ thiết bị, độ lệch tay
    clock.py          đồng hồ theo vị trí phim do plugin báo
  tests/              pytest (không mạng, không thiết bị audio)
iina-plugin/
  VoiceOver.iinaplugin/lib.js   logic thuần (test được)
  src/main.src.js, Info.json    gắn IINA API, menu + phím tắt
  test/                         node --test
scripts/
  build-plugin.sh   lib.js + main.src.js -> build/VoiceOver.iinaplugin/main.js
  link-plugin.sh    symlink plugin vào IINA (dev)
  install.sh        cài companion + plugin
docs/               tài liệu; docs/superpowers/specs = thiết kế
```

Lệnh: `cd companion && uv run pytest -q`; `node --test iina-plugin/test/lib.test.js iina-plugin/test/main.test.js`.
