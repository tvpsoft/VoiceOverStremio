"""Benchmark VieNeu-TTS speed (RTF = synth_time / audio_duration) on movie-like lines."""
import statistics
import sys
import time
from pathlib import Path

from vieneu import Vieneu

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")

SENTENCES = [
    "Anh đi đâu vậy?",
    "Tôi không biết gì cả.",
    "Đừng lo, mọi chuyện sẽ ổn thôi.",
    "Cô ấy đã rời khỏi thành phố từ tối qua.",
    "Chúng ta phải đi ngay bây giờ, không còn thời gian nữa.",
    "Em có chắc là anh có thể tin tưởng ông ta không?",
    "Hãy nhìn vào mắt tôi và nói sự thật.",
    "Mười năm rồi, tôi vẫn chưa quên được ngày hôm đó.",
    "Cảm ơn anh đã giúp đỡ tôi trong lúc khó khăn.",
    "Cậu nghĩ mình đang làm gì ở đây vậy?",
    "Họ sẽ tìm thấy chúng ta trước khi trời sáng.",
    "Tôi xin lỗi, nhưng tôi không thể làm điều đó.",
    "Mẹ ơi, con muốn về nhà.",
    "Nếu ông muốn gặp con gái mình, hãy làm theo lời tôi.",
    "Chuyện này không đơn giản như cô nghĩ đâu.",
    "Chạy đi! Nhanh lên!",
    "Tôi đã sống cả đời mình trong sự dối trá, và bây giờ đã đến lúc phải nói ra tất cả.",
    "Bác sĩ nói bệnh tình của ông ấy đang tiến triển rất tốt.",
    "Ngày mai chúng ta sẽ gặp nhau ở quán cà phê gần nhà ga.",
    "Anh yêu em, dù thế nào đi nữa.",
]


def bench(label, mode):
    t0 = time.perf_counter()
    tts = Vieneu() if mode is None else Vieneu(mode=mode)
    load = time.perf_counter() - t0
    tts.infer("Xin chào.")  # warm-up
    rtfs = []
    for i, s in enumerate(SENTENCES):
        t = time.perf_counter()
        audio = tts.infer(s)
        dt = time.perf_counter() - t
        dur = len(audio) / tts.sample_rate
        rtfs.append(dt / dur)
        if i < 3:
            tts.save(audio, OUT / f"bench_{label}_{i}.wav")
    rtfs.sort()
    p95 = rtfs[min(len(rtfs) - 1, int(round(0.95 * len(rtfs) + 0.5)) - 1)]
    print(f"[{label}] load={load:.1f}s sr={tts.sample_rate} "
          f"RTF mean={statistics.mean(rtfs):.3f} p95={p95:.3f} max={rtfs[-1]:.3f}", flush=True)


if __name__ == "__main__":
    bench("v3turbo", None)
    bench("v3nano", "v3nano")
