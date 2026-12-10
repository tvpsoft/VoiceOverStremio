# VoiceOver Stremio Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Đọc phụ đề tiếng Việt thành tiếng (VieNeu-TTS) khớp thời gian khi xem phim Stremio mở bằng IINA trên Mac.

**Architecture:** Plugin IINA (JS) gửi trạng thái phát (vị trí, pause, speed, sub-delay, track phụ đề) mỗi 250 ms tới chương trình phụ Python qua HTTP 127.0.0.1. Chương trình phụ tự nhận dạng phim, tải phụ đề VI từ addon OpenSubtitles v3 của Stremio, tạo giọng trước bằng VieNeu, phát ra loa theo lịch, và trả về cờ `speaking` để plugin giảm tiếng phim.

**Tech Stack:** Python ≥3.10 + `uv`, `vieneu`, `guessit`, `pysubs2`, `charset-normalizer`, `httpx`, `numpy`, `soundfile`, `sounddevice`, `audiotsm`, `pytest`; IINA plugin JavaScript; `node --test` cho phần JS thuần.

**Spec:** `docs/superpowers/specs/2026-12-10-voiceover-stremio-design.md`

## Global Constraints

- Chỉ macOS (M2 Max). Server chỉ bind `127.0.0.1`, cổng mặc định `47811`.
- Chỉ đọc phụ đề tiếng Việt (`lang == "vie"`); không dịch; không phụ đề nhúng.
- Một giọng cho cả phim. Mặc định VieNeu v3-Turbo; dự phòng `say -v Linh` **chỉ khi VieNeu không chạy được**.
- Câu chưa tạo kịp → bỏ qua (không dùng giọng dự phòng).
- Mặc định: giảm tiếng phim còn `0.30` khi đọc; tăng tốc giọng tối đa `1.3×`; bỏ câu khi trễ `> 2.0 s`; tạo trước `90 s`.
- Phim phải luôn xem được bình thường khi chương trình phụ lỗi; plugin không bao giờ để âm lượng kẹt ở mức đã giảm.
- File cấu hình: `~/.config/voiceover-stremio/config.toml`. Cache: `~/Library/Caches/VoiceOverStremio/`.

**Đã xác minh khi lập kế hoạch (2026-12-10):**
- Streaming server Stremio: `GET http://127.0.0.1:11470/<infohash>/<fileIdx>/stats.json` → có `streamName` (tên file thật, vd. `Resident.Alien.S01E01.1080p.BluRay.x265-RARBG[eztv.re].mp4`).
- Cinemeta: `GET https://v3-cinemeta.strem.io/catalog/{movie|series}/top/search=<q>.json` → `metas[].{id,name,releaseInfo}`.
- OpenSubtitles v3: `GET https://opensubtitles-v3.strem.io/subtitles/{movie|series}/<id>.json` (series id `tt…:S:E`) → `subtitles[].{id,url,lang,subtitleFileName,movieReleaseName,releaseGroup}`; lang tiếng Việt = `"vie"`; URL trả về đã là UTF-8. Tham số `videoHash` **không** lọc kết quả → bỏ ưu tiên khớp hash trong spec, chỉ xếp hạng theo tên bản phát hành.
- Phụ đề VI thường có dòng credit đầu phim, vd. `PHIM: KÝ SINH TRÙNG 2019 / PHỤ ĐỀ: YuWeiSub`.
- IINA plugin API: `iina.event.on("iina.file-loaded", url=>…)`, `"mpv.<prop>.changed"`, `"mpv.end-file"`; `mpv.getNumber/getFlag/getString/getNative/set`; `core.osd`, `core.status.{position,paused,speed,url,title}`; `http.get/post` → `Promise<{text,data,statusCode}>` (cần permission `network-request`); `utils.exec(file,args)` (permission `file-system`); `menu.item(title, action, {keyBinding})`; `setInterval` có sẵn. Dev install: symlink thư mục plugin vào `~/Library/Application Support/com.colliderli.iina/plugins/<name>.iinaplugin-dev`.

## Review Focus

1. **Tua liên tục, nhanh** (tới/lui nhiều lần trong 1 s) → không phát âm thanh cũ, không phát hai câu chồng nhau. Test: Task 6 `test_seek_drops_pending_and_stops_voice`, Task 8 `test_flush_stops_current_clip`.
2. **Dòng credit / không phải lời thoại** (`PHỤ ĐỀ: …`, `Dịch: …`, `Sub by …`, chỉ còn ký tự rỗng) → không đọc. Test: Task 2 `test_drops_credit_lines`.
3. **Chương trình phụ chết giữa phim** → plugin trả âm lượng về mức người dùng, OSD một lần, phim chạy tiếp; companion không nhận heartbeat 3 s thì tự dừng giọng. Test: Task 10 `restores volume when companion unreachable`, Task 9 `test_heartbeat_timeout_pauses`.
4. **Người dùng chỉnh âm lượng khi đang giảm tiếng** → khi hết đọc trả về mức mới người dùng chọn, không phải mức cũ. Test: Task 10 `user volume change while ducked becomes new base`.
5. **Torrent season pack** (URL `…/<hash>/<idx>`) → lấy tên tập theo `idx`, không lấy tên cả gói. Test: Task 3 `test_resolve_stremio_torrent_uses_stream_name`.

---

### Task 0: Khởi tạo repo + đo tốc độ VieNeu (cổng quyết định)

**Files:**
- Create: `.gitignore`, `companion/pyproject.toml`, `companion/src/voiceover/__init__.py`, `companion/scripts/bench_tts.py`, `docs/tts-benchmark.md`

**Interfaces:**
- Produces: package `voiceover` (src layout), script console `voiceover-companion = "voiceover.__main__:main"`; quyết định `tts_model` mặc định (`"turbo"` hoặc `"v3nano"`) ghi trong `docs/tts-benchmark.md`.

- [ ] **Step 1:** `git init` ở gốc repo; `.gitignore` gồm `.venv/`, `__pycache__/`, `*.wav`, `.pytest_cache/`.
- [ ] **Step 2:** `companion/pyproject.toml`: `requires-python = ">=3.10"`, deps ở Tech Stack, dev dep `pytest`, build backend `hatchling`. Chạy `cd companion && uv sync` → thành công.
- [ ] **Step 3:** `scripts/bench_tts.py`: nạp `Vieneu()` (và `Vieneu(mode="v3nano")`), đọc 20 câu tiếng Việt cố định trong script (câu thoại phim 3–15 từ), in cho mỗi model: thời gian nạp, RTF trung bình, RTF p95, sample rate. Lưu 3 file mẫu `bench_<model>_<i>.wav` vào scratch.
- [ ] **Step 4:** Chạy `uv run python scripts/bench_tts.py`. Ghi kết quả vào `docs/tts-benchmark.md`. Quy tắc: Turbo RTF p95 `< 0.8` → mặc định `v3turbo`; ngược lại `v3nano`. Nếu cả hai `≥ 1.0` → DỪNG, báo người dùng.
- [ ] **Step 5:** Commit `chore: scaffold companion + TTS benchmark`.

### Task 1: Cấu hình

**Files:** Create `companion/src/voiceover/config.py`; Test `companion/tests/test_config.py`

**Interfaces:**
- Produces:
```python
@dataclass
class Config:
    voice: str = "Hải Đăng"
    tts_model: str = "v3turbo"        # từ Task 0 ("v3turbo" | "v3nano")
    duck_ratio: float = 0.30
    max_speedup: float = 1.3
    max_lag_s: float = 2.0
    lookahead_s: float = 90.0
    port: int = 47811
    device_offsets_ms: dict[str, int] = field(default_factory=dict)
    cache_dir: Path = Path("~/Library/Caches/VoiceOverStremio").expanduser()
def load_config(path: Path | None = None) -> Config
def save_device_offset(path: Path | None, device: str, offset_ms: int) -> None
```

- [ ] **Step 1: Failing tests** — `test_defaults_when_file_missing` (file không tồn tại → `Config()`), `test_partial_toml_overrides` (`duck_ratio = 0.5` → 0.5, còn lại mặc định), `test_save_device_offset_roundtrip` (`save_device_offset(p,"AirPods Pro",180)` rồi `load_config(p).device_offsets_ms == {"AirPods Pro":180}`), `test_unknown_key_ignored`.
- [ ] **Step 2:** `uv run pytest tests/test_config.py -v` → FAIL.
- [ ] **Step 3:** Implement bằng `tomllib` (3.11+; dùng `tomli` khi 3.10); ghi bằng tạo TOML thủ công (bảng `[device_offsets_ms]`, key có dấu cách được quote).
- [ ] **Step 4:** Tests PASS.
- [ ] **Step 5:** Commit `feat: config loading`.

### Task 2: Đọc + làm sạch phụ đề

**Files:** Create `companion/src/voiceover/subs/__init__.py`, `subs/parse.py`, `subs/clean.py`; Test `companion/tests/test_subs.py`

**Interfaces:**
- Produces:
```python
@dataclass(frozen=True)
class Cue: index: int; start: float; end: float; text: str   # giây
def parse_subtitles(data: bytes, filename_hint: str = "") -> list[Cue]   # srt/vtt/ass, sắp theo start, index 0..n-1
def clean_text(text: str) -> str | None        # None = không đọc
def clean_cues(cues: list[Cue]) -> list[Cue]   # bỏ câu None, giữ start/end, đánh lại index
```

- [ ] **Step 1: Failing tests**
```python
def test_parse_srt_utf8(): cues = parse_subtitles(SRT_BYTES); assert cues[0] == Cue(0, 88.0, 89.74, "Rồi, xong luôn")
def test_parse_cp1258_fallback(): # bytes "Xin chào" mã hoá windows-1258 → text "Xin chào"
def test_parse_vtt_and_ass(): ...  # mỗi loại 1 cue đúng start/text
def test_strip_tags(): assert clean_text("<i>Chạy đi!</i>") == "Chạy đi!"; assert clean_text("{\\an8}Ở đây") == "Ở đây"
def test_drop_music_and_annotations(): assert clean_text("♪ la la ♪") is None; assert clean_text("[tiếng nhạc]") is None; assert clean_text("(cười) Thật à?") == "Thật à?"
def test_strip_speaker_prefix(): assert clean_text("JOHN: Đi thôi") == "Đi thôi"; assert clean_text("- Anh à?\n- Gì?") == "Anh à? Gì?"
def test_drops_credit_lines(): assert clean_text("PHIM: KÝ SINH TRÙNG 2019\nPHỤ ĐỀ: YuWeiSub") is None; assert clean_text("Dịch: abc") is None; assert clean_text("Sub by XYZ") is None; assert clean_text("  ...  ") is None
def test_clean_cues_reindexes(): ...
```
- [ ] **Step 2:** PASS→FAIL check.
- [ ] **Step 3:** `pysubs2` để parse (format theo nội dung, hint từ tên file); decode: thử UTF-8 (bỏ BOM), sau đó `charset_normalizer` với ưu tiên `cp1258`, `cp1252`. Credit regex (không phân biệt hoa thường, theo dòng): `^(phụ đề|phu de|dịch|biên dịch|người dịch|sub(bed)? by|translated by|phim|timing|encode)\s*[:\-]`. Cue có mọi dòng là credit → None; chỉ còn dấu câu/khoảng trắng → None.
- [ ] **Step 4:** PASS. **Step 5:** Commit `feat: subtitle parse and clean`.

### Task 3: Nhận dạng phim

**Files:** Create `companion/src/voiceover/identify/__init__.py`, `identify/filename.py`, `identify/media.py`; Test `companion/tests/test_identify.py` (httpx `MockTransport`)

**Interfaces:**
- Produces:
```python
def resolve_filename(url: str, title: str | None, client: httpx.Client) -> str | None
@dataclass(frozen=True)
class MediaGuess: kind: Literal["movie","series"]; title: str; year: int | None; season: int | None; episode: int | None
def guess_media(filename: str) -> MediaGuess | None
def lookup_stremio_id(guess: MediaGuess, client: httpx.Client) -> str | None   # "tt123" hoặc "tt123:2:3"
```

- [ ] **Step 1: Failing tests**
  - `test_resolve_stremio_torrent_uses_stream_name`: url `http://127.0.0.1:11470/7707…b551/2` → mock `/7707…b551/2/stats.json` trả `{"streamName":"Resident.Alien.S01E04…mp4","name":"Resident.Alien.S01…"}` → trả `streamName`.
  - `test_resolve_http_url_last_segment`: `https://x/dl/The%20Office.S02E03.1080p.mkv?token=a` → `"The Office.S02E03.1080p.mkv"`.
  - `test_resolve_falls_back_to_title` khi URL không có phần mở rộng video và stats lỗi.
  - `test_guess_series` (`The.Office.S02E03…` → series, "The Office", season 2, episode 3), `test_guess_movie_year` (`Parasite.2019.720p…` → movie, 2019).
  - `test_lookup_prefers_year_match`: mock Cinemeta trả `[The Office 2001, The Office 2005]`, guess year None + series → chọn kết quả đầu; với year 2005 → `tt0386676`; series → `"tt0386676:2:3"`.
  - `test_lookup_none_when_no_results`.
- [ ] **Step 2:** FAIL. **Step 3:** Regex torrent URL `^https?://(127\.0\.0\.1|localhost):11470/([0-9a-f]{40})/(\d+)`; `guessit` cho guess; Cinemeta query = `quote(title)`; chọn meta có `releaseInfo` bắt đầu bằng `str(year)` nếu có year, ngược lại meta đầu. Timeout HTTP 5 s.
- [ ] **Step 4:** PASS. **Step 5:** Commit `feat: media identification`.

### Task 4: Tìm + chọn + tải phụ đề

**Files:** Create `companion/src/voiceover/subs/fetch.py`; Test `companion/tests/test_fetch.py`

**Interfaces:**
- Consumes: `MediaGuess.kind`, stremio id (Task 3), `parse_subtitles` (Task 2).
- Produces:
```python
@dataclass(frozen=True)
class SubEntry: id: str; url: str; release_name: str; file_name: str
def list_vietnamese(kind: str, stremio_id: str, client: httpx.Client) -> list[SubEntry]
def rank(entries: list[SubEntry], video_filename: str) -> list[SubEntry]
def download(entry: SubEntry, client: httpx.Client) -> bytes
```

- [ ] **Step 1: Failing tests** — `test_filters_vie_only` (fixture JSON 3 mục eng/vie/vie → 2), `test_rank_prefers_release_match` (video `Parasite.2019.720p.BluRay.x264-REGRET.mkv`; entries `[Collab] Parasite 2019` và `parasite.2019.multi.1080p.bluray.x264-lost` → mục bluray/x264 đứng đầu), `test_rank_stable_when_tie` (giữ thứ tự addon), `test_series_url_format` (gọi `/subtitles/series/tt0386676:2:3.json`).
- [ ] **Step 2:** FAIL. **Step 3:** Điểm = Jaccard trên token chữ thường tách bởi `[.\-_\s\[\]()]` của `release_name + file_name` vs tên video, cộng thêm 1.0 nếu trùng release group (token cuối sau `-`). Sort ổn định giảm dần.
- [ ] **Step 4:** PASS. **Step 5:** Commit `feat: fetch vietnamese subtitles`.

### Task 5: TTS, khớp độ dài, cache

**Files:** Create `companion/src/voiceover/tts/__init__.py`, `tts/engine.py`, `tts/fit.py`, `companion/src/voiceover/cache.py`; Test `companion/tests/test_tts.py`, `test_cache.py`

**Interfaces:**
- Produces:
```python
@dataclass
class Clip:
    samples: np.ndarray  # float32 mono
    sample_rate: int
    @property
    def duration(self) -> float
class TTSEngine(Protocol):
    name: str
    def synthesize(self, text: str) -> Clip
class VieNeuEngine:  def __init__(self, voice: str, model: str)            # name = f"vieneu-{model}-{voice}"
class SayEngine:     def __init__(self, voice: str = "Linh")               # name = "say-Linh"
def make_engine(cfg: Config) -> TTSEngine   # VieNeu; nạp lỗi → SayEngine + log cảnh báo
def stretch(clip: Clip, speed: float) -> Clip          # giữ cao độ; speed==1 → trả nguyên
def fit_to_slot(clip: Clip, slot_s: float, max_speedup: float) -> Clip  # speed = clamp(dur/slot, 1.0, max_speedup)
def slot_for(cues: list[Cue], i: int) -> float          # cues[i+1].start - cues[i].start; cue cuối: end-start+2.0
class AudioCache:
    def __init__(self, root: Path)
    def get(self, sub_sha: str, engine: str, cue_index: int) -> Clip | None
    def put(self, sub_sha: str, engine: str, cue_index: int, clip: Clip) -> None
```

- [ ] **Step 1: Failing tests** — `test_fit_no_stretch_when_fits` (clip 1.0 s, slot 2.0 → duration 1.0), `test_fit_speeds_up` (clip 2.4 s, slot 2.0 → ≈2.0 ±0.05), `test_fit_caps_speedup` (clip 4.0 s, slot 2.0, max 1.3 → ≈3.08 ±0.05), `test_slot_for_last_cue`, `test_say_engine_produces_audio` (skip nếu không có `say`; text "Xin chào" → duration > 0.3), `test_cache_roundtrip` (put/get bằng nhau, sample_rate giữ nguyên; key khác → None), `test_make_engine_falls_back` (monkeypatch VieNeuEngine ném lỗi → `SayEngine`).
- [ ] **Step 2:** FAIL. **Step 3:** `stretch` dùng `audiotsm` WSOLA; `SayEngine` chạy `say -v Linh -o <tmp>.aiff` rồi đọc bằng `soundfile`; cache lưu FLAC tại `root/<sub_sha>/<engine>/<cue_index>.flac`. VieNeu: `Vieneu(mode=cfg.tts_model)` (`"v3turbo"` | `"v3nano"`), `audio = tts.infer(text, voice=…)` là float32 ndarray, sample rate = `tts.sample_rate`. Nạp model mất ~32 s trên M2 Max.
- [ ] **Step 4:** PASS. **Step 5:** Commit `feat: tts engines, fitting, cache`.

### Task 6: Đồng hồ phát + bộ lập lịch (logic thuần)

**Files:** Create `companion/src/voiceover/clock.py`, `companion/src/voiceover/planner.py`; Test `companion/tests/test_planner.py`

**Interfaces:**
- Produces:
```python
@dataclass
class PlaybackState: position: float; paused: bool; speed: float; sub_delay: float
class PlaybackClock:
    def update(self, st: PlaybackState, now: float) -> bool   # True nếu là seek (lệch > 1.0 s so với dự đoán)
    def media_time(self, now: float) -> float                 # position + (now-at)*speed khi không pause
    @property
    def state(self) -> PlaybackState | None
@dataclass(frozen=True)
class Decision: cue_index: int; action: Literal["play","skip"]
class Planner:
    def __init__(self, cues: list[Cue], max_lag_s: float)
    def reset(self, media_time: float) -> None          # mọi cue có start < media_time coi như đã xử lý
    def tick(self, t: float, sub_delay: float, voice_free_at: float,
             ready: Callable[[int], float | None]) -> list[Decision]
    def next_due(self, t: float, sub_delay: float) -> float | None  # thời điểm (media) của cue kế tiếp chưa xử lý
```
`t` = media time đã cộng độ trễ đầu ra + offset (Task 8 tính). `ready(i)` trả độ dài clip đã fit (giây) hoặc None.

Thuật toán `tick` (duyệt cue chưa xử lý theo thứ tự, `eff = cue.start + sub_delay`, dừng khi `eff > t`):
```
d = ready(i)
if d is None:                       -> skip (chưa tạo kịp)
elif t - eff > max_lag:             -> skip (trễ)
elif voice_free_at > t:             -> nếu voice_free_at - eff > max_lag: skip; ngược lại DỪNG duyệt (chờ)
else:                               -> play; voice_free_at = t + d
```

- [ ] **Step 1: Failing tests** — `test_clock_extrapolates_with_speed` (pos 10, speed 1.5, +2 s → 13), `test_clock_paused_freezes`, `test_clock_detects_seek` (dự đoán 12, báo 40 → True; báo 12.2 → False), `test_plays_due_ready_cue`, `test_skips_not_ready`, `test_skips_when_late_over_2s` (eff 10, t 12.5 → skip), `test_waits_while_voice_busy_then_plays` (voice_free_at 11 với eff 10.5, t 10.6 → []; t 11.0 → play), `test_skips_when_queue_lag_exceeds` (voice_free_at 13, eff 10.5 → skip), `test_sub_delay_shifts` (start 10, delay 1.5, t 11.0 → []; t 11.5 → play), `test_seek_drops_pending_and_stops_voice` (reset(100) rồi tick(100.1) không bao giờ trả cue start < 100), `test_overlapping_cues_in_order` (hai cue cùng start → play cái đầu, cái sau chờ/skip theo quy tắc).
- [ ] **Step 2:** FAIL. **Step 3:** Implement như trên. **Step 4:** PASS. **Step 5:** Commit `feat: playback clock and planner`.

### Task 7: Bộ tạo giọng trước

**Files:** Create `companion/src/voiceover/generator.py`; Test `companion/tests/test_generator.py`

**Interfaces:**
- Consumes: `Cue`, `TTSEngine`, `fit_to_slot`, `slot_for`, `AudioCache`.
- Produces:
```python
class Generator:
    def __init__(self, cues: list[Cue], sub_sha: str, engine: TTSEngine, cache: AudioCache, cfg: Config)
    def start(self) -> None; def stop(self) -> None          # 1 thread nền
    def set_position(self, media_time: float) -> None         # gọi mỗi heartbeat; seek → đổi ưu tiên ngay
    def get(self, cue_index: int) -> Clip | None              # clip đã fit; None nếu chưa có
```
Ưu tiên: cue đầu tiên có `start >= media_time` trở đi, tới `media_time + lookahead_s`; bỏ qua cue đã có trong bộ nhớ/cache. Giữ trong RAM chỉ cue trong `[media_time-10, media_time+lookahead_s]`.

- [ ] **Step 1: Failing tests** (engine giả ghi lại thứ tự text) — `test_generates_in_order_from_position`, `test_seek_reprioritizes` (set_position(500) → cue kế tiếp sau 500 được tạo trước các cue < 500 còn lại), `test_uses_cache_without_engine_call`, `test_respects_lookahead`, `test_engine_error_skips_cue_not_crash`.
- [ ] **Step 2:** FAIL. **Step 3–4:** Implement (`threading.Event` để đánh thức khi seek), PASS. **Step 5:** Commit `feat: lookahead generator`.

### Task 8: Phát âm thanh + độ trễ thiết bị

**Files:** Create `companion/src/voiceover/audio_out.py`; Test `companion/tests/test_audio_out.py`

**Interfaces:**
- Produces:
```python
class VoiceOutput:
    def __init__(self, cfg: Config)
    def play(self, clip: Clip, speed: float = 1.0) -> float   # stretch thêm theo tốc độ phim; trả thời lượng thực (s)
    def flush(self) -> None                                    # dừng ngay clip đang phát
    def busy_remaining(self) -> float                          # giây còn lại của clip đang phát
    def device_name(self) -> str
    def latency_s(self) -> float                               # stream.latency + device_offsets_ms[device]/1000
    def adjust_offset(self, delta_ms: int) -> int              # lưu bằng save_device_offset; trả offset mới
    def close(self) -> None
```
Một `sounddevice.OutputStream` mono float32 với callback đọc từ buffer hiện tại; resample clip về sample rate của stream. Thread theo dõi thiết bị đầu ra mặc định mỗi 2 s; đổi thiết bị → mở lại stream, cập nhật latency.

- [ ] **Step 1: Failing tests** (inject hàm tạo stream giả) — `test_busy_remaining_counts_down`, `test_flush_stops_current_clip`, `test_latency_includes_device_offset` (device "AirPods", offset 180 → latency = base + 0.18), `test_device_change_reopens_stream`, `test_play_at_speed_shortens` (clip 2 s, speed 2 → ≈1 s).
- [ ] **Step 2:** FAIL. **Step 3–4:** Implement, PASS. **Step 5:** Commit `feat: voice output with device latency`.

### Task 9: Phiên làm việc + HTTP server + entrypoint

**Files:** Create `companion/src/voiceover/session.py`, `server.py`, `__main__.py`; Test `companion/tests/test_session.py`, `test_server.py`

**Interfaces:**
- Consumes: tất cả Task 1–8.
- Produces HTTP (JSON, chỉ `127.0.0.1:<port>`):
  - `GET /health` → `{"ok": true, "engine": "<name>"}`
  - `POST /session` `{"url": str, "title": str|null}` → `{"ok": true}`; khởi động nhận dạng + tải phụ đề trong thread.
  - `POST /state` `{"position": float, "paused": bool, "speed": float, "sub_delay": float, "sub_file": str|null, "enabled": bool}` → `{"speaking": bool, "osd": [str]}` (osd = thông báo mới kể từ lần trước, mỗi thông báo trả đúng 1 lần).
  - `POST /offset` `{"delta_ms": int}` → `{"device": str, "offset_ms": int}`
  - `POST /stop` → `{"ok": true}` (dừng phiên, flush giọng).
- `class Session` điều phối: `on_state(st, sub_file, enabled, now) -> (speaking, osd)`; vòng lặp phát 20 ms: `t = clock.media_time(now) + output.latency_s()`, `voice_free_at = t + output.busy_remaining()`, `planner.tick(t, st.sub_delay, voice_free_at, ready=lambda i: (c.duration / st.speed) if (c := generator.get(i)) else None)`, play → `output.play(generator.get(i), speed=st.speed)`. Seek (`clock.update` True) → `planner.reset`, `output.flush`, `generator.set_position`. `speaking = output.busy_remaining() > 0 or (next_due - t) < 0.3`.
- Thông báo OSD (đúng chuỗi): `"Đang tìm phụ đề tiếng Việt…"`, `"Đã tải phụ đề: <file_name>"`, `"Không tìm thấy phụ đề tiếng Việt — hãy chọn phụ đề trong IINA"`, `"Đang dùng phụ đề: <basename>"` (khi `sub_file` đổi), `"Thuyết minh: bật"` / `"Thuyết minh: tắt"`.
- Dự phòng A: `sub_file` khác `None` và khác file đang đọc → parse file đó, thay cues/planner/generator.
- `__main__.main()`: `voiceover-companion serve`; nếu cổng đã bị chiếm bởi một companion khác (`/health` ok) → thoát 0.

- [ ] **Step 1: Failing tests** (engine/output/HTTP giả) — `test_session_happy_path_downloads_and_osd`, `test_not_found_osd`, `test_sub_file_switch_reloads_cues`, `test_disabled_flushes_and_not_speaking`, `test_seek_flushes_output`, `test_heartbeat_timeout_pauses` (không có `/state` 3 s → flush, coi như pause), `test_osd_messages_delivered_once`, `test_server_endpoints_roundtrip` (chạy server ở cổng ngẫu nhiên).
- [ ] **Step 2:** FAIL. **Step 3:** Server dùng `http.server.ThreadingHTTPServer`. **Step 4:** PASS (`uv run pytest -v` toàn bộ). **Step 5:** Commit `feat: session orchestration and local HTTP API`.

### Task 10: Plugin IINA — logic thuần

**Files:** Create `iina-plugin/VoiceOver.iinaplugin/lib.js`; Test `iina-plugin/test/lib.test.js`

**Interfaces:**
- Produces (CommonJS `module.exports`):
```js
createDucker({ getVolume, setVolume, ratio = 0.30, steps = 5 })  // → { update(speaking:boolean), restore(), onUserVolume(v) }
findExternalSubFile(trackList)  // mpv track-list → external-filename của track sub đang selected, hoặc null
buildStatePayload({ position, paused, speed, subDelay, subFile, enabled })  // → object đúng schema POST /state
createReporter({ osd })  // → { fail(), ok() }  fail() chỉ gọi osd("Không kết nối được chương trình thuyết minh") một lần cho tới khi ok()
```
- [ ] **Step 1: Failing tests** (`node:test`) — `ducks to 30% and restores`, `user volume change while ducked becomes new base` (base 80, duck → 24, user đặt 50 khi đang duck → hết đọc về 50), `restores volume when companion unreachable` (gọi `restore()` → về base), `ignores own setVolume in onUserVolume`, `findExternalSubFile picks selected external`, `findExternalSubFile null for embedded`, `reporter shows osd once`.
- [ ] **Step 2:** `node --test iina-plugin/test/` → FAIL. **Step 3–4:** Implement, PASS. **Step 5:** Commit `feat(plugin): pure logic`.

### Task 11: Plugin IINA — main.js + kiểm thử tay

**Files:** Create `iina-plugin/VoiceOver.iinaplugin/Info.json`, `main.js`, `scripts/link-plugin.sh`

**Interfaces:**
- Consumes: `lib.js` (Task 10), HTTP API (Task 9).
- `Info.json`: `name "VoiceOver Stremio"`, `identifier "com.voiceover.stremio"`, `version "0.1.0"`, `author {"name":"VoiceOver"}`, `entry "main.js"`, `permissions ["show-osd","network-request","file-system"]`, `allowedDomains ["127.0.0.1"]`, `preferenceDefaults {"companionPath":"~/.local/bin/voiceover-companion","port":47811}`.
- `main.js`:
  - `iina.file-loaded` → `GET /health`; lỗi → `utils.exec(resolvePath(companionPath), ["serve"])` (không await), thử lại `/health` tới 10 s; rồi `POST /session {url: core.status.url, title: core.status.title}`.
  - `setInterval(250)`: `POST /state` với `buildStatePayload` (`position`/`paused`/`speed` từ `core.status`, `subDelay = mpv.getNumber("sub-delay")`, `subFile = findExternalSubFile(mpv.getNative("track-list"))`); kết quả → `ducker.update(speaking)`, `core.osd` từng dòng `osd`; lỗi → `ducker.restore()`, `reporter.fail()`.
  - `mpv.volume.changed` → `ducker.onUserVolume(mpv.getNumber("volume"))`.
  - `mpv.end-file` / `iina.window-will-close` → `ducker.restore()`, `POST /stop`, clearInterval.
  - Menu: `"Bật/tắt thuyết minh"` keyBinding `"Ctrl+Alt+v"`; `"Giọng đọc sớm hơn 50 ms"` `"Ctrl+Alt+["` và `"Giọng đọc muộn hơn 50 ms"` `"Ctrl+Alt+]"` → `POST /offset {delta_ms: ∓50}`, OSD `"Độ lệch <device>: <offset_ms> ms"`.
- `scripts/link-plugin.sh`: symlink tới `~/Library/Application Support/com.colliderli.iina/plugins/VoiceOver.iinaplugin-dev`.

- [ ] **Step 1:** Viết file; nếu IINA không hỗ trợ `require("./lib.js")`, gộp `lib.js` vào `main.js` bằng một bước build nhỏ trong `link-plugin.sh` (ghi chú lại).
- [ ] **Step 2:** `uv tool install --editable ./companion` → `~/.local/bin/voiceover-companion` tồn tại; `scripts/link-plugin.sh`; khởi động lại IINA.
- [ ] **Step 3: Kiểm thử tay (ghi kết quả vào `docs/manual-test.md`)** — Stremio → phim có phụ đề VI (vd. Parasite 2019) mở bằng IINA: (a) OSD tìm → tải; (b) giọng khớp câu, tiếng phim giảm/khôi phục; (c) pause/tua tới/tua lui/speed 1.5×; (d) `sub-delay` ±1 s giọng theo; (e) tắt companion (`pkill -f voiceover-companion`) giữa phim → âm lượng về bình thường, OSD một lần; (f) đổi loa ↔ AirPods giữa phim, chỉnh `Ctrl+Alt+[`/`]`; (g) phim không có phụ đề VI → OSD không tìm thấy, chọn file .srt tay trong IINA → giọng chạy; (h) torrent season pack chọn tập 3 → đúng phụ đề tập 3.
- [ ] **Step 4:** Commit `feat(plugin): IINA integration`.

### Task 12: Tài liệu + cài đặt

**Files:** Create `README.md`, `docs/project-overview-pdr.md`, `docs/codebase-summary.md`, `docs/system-architecture.md`, `docs/deployment-guide.md`, `scripts/install.sh`

- [ ] **Step 1:** `scripts/install.sh`: kiểm tra `uv`, IINA; `uv tool install ./companion`; tải model lần đầu (`voiceover-companion serve` tự nạp); link/pack plugin (`iina-plugin pack` → `.iinaplgz`).
- [ ] **Step 2:** README: mô tả, yêu cầu (macOS, IINA ≥1.4, Stremio → Settings → Player → external player IINA), cài đặt, phím tắt, cấu hình `config.toml` (liệt kê khoá Task 1), xử lý sự cố.
- [ ] **Step 3:** docs/* ngắn gọn theo cấu trúc ở trên, trỏ về spec.
- [ ] **Step 4:** Chạy `scripts/install.sh` trên máy sạch (hoặc sau `uv tool uninstall`) → cài lại thành công. Commit `docs: readme, install script`.
