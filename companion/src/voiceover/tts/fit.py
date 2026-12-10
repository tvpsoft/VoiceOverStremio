"""Duration fitting: pitch-preserving time stretch (WSOLA) and slot computation."""

from __future__ import annotations

import numpy as np
from audiotsm import wsola
from audiotsm.io.array import ArrayReader, ArrayWriter

from voiceover.subs.parse import Cue
from voiceover.tts.engine import Clip


def stretch(clip: Clip, speed: float) -> Clip:
    """Speed the clip up by `speed` without changing pitch. speed == 1 returns clip."""
    if speed == 1.0 or len(clip.samples) == 0:
        return clip
    data = np.ascontiguousarray(clip.samples, dtype=np.float32).reshape(1, -1)
    reader = ArrayReader(data)
    writer = ArrayWriter(channels=1)
    # Short frames (~16 ms) keep output length within ~1% of len/speed for speech.
    frame = max(64, int(clip.sample_rate * 0.016) // 4 * 4)
    tsm = wsola(channels=1, speed=speed, frame_length=frame, synthesis_hop=frame // 4)
    tsm.run(reader, writer)
    out = np.asarray(writer.data, dtype=np.float32).reshape(-1)
    return Clip(out, clip.sample_rate)


def fit_to_slot(clip: Clip, slot_s: float, max_speedup: float) -> Clip:
    """Speed up so the clip fits slot_s; speed = clamp(dur/slot, 1.0, max_speedup)."""
    if slot_s <= 0:
        speed = max_speedup
    else:
        speed = min(max(clip.duration / slot_s, 1.0), max_speedup)
    return stretch(clip, speed)


def slot_for(cues: list[Cue], i: int) -> float:
    """Time available for cue i: gap to next cue start; last cue gets duration + 2 s."""
    if i + 1 < len(cues):
        return cues[i + 1].start - cues[i].start
    return cues[i].end - cues[i].start + 2.0
