# TTS benchmark (VieNeu-TTS)

Machine: Apple M2 Max, macOS, Python 3.12, vieneu 3.8.7. CPU/ONNX.
Script: `companion/scripts/bench_tts.py` (20 Vietnamese movie-style lines, 1 warm-up call, RTF = synth time / audio duration).

| model | load | sample rate | RTF mean | RTF p95 | RTF max |
|---|---|---|---|---|---|
| v3turbo (default `Vieneu()`) | 32.5s (incl. first download) | 48 kHz | 0.273 | 0.383 | 0.383 |
| v3nano (`Vieneu(mode="v3nano")`) | 18.1s | 24 kHz | 0.284 | 0.556 | 0.556 |

## Decision

Rule: Turbo RTF p95 < 0.8 -> Turbo default. 0.383 < 0.8 -> **default `tts_model = "v3turbo"`**; `"v3nano"` stays as fallback for weak CPUs.

Notes:
- The brief's "turbo" maps to vieneu mode `"v3turbo"`. In vieneu 3.8.7, mode `"turbo"` is the legacy v1/v2 GGUF backend (needs llama-cpp-python); do not use it.
- API: `audio = tts.infer(text)` returns a float32 numpy array; `tts.sample_rate` gives the rate (48000 turbo, 24000 nano); duration = len(audio)/tts.sample_rate.
