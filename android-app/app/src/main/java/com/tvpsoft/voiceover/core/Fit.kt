package com.tvpsoft.voiceover.core

/** Time available for cue i: gap to the next cue; the last cue gets its duration + 2 s. */
fun slotFor(cues: List<Cue>, i: Int): Double =
    if (i + 1 < cues.size) cues[i + 1].start - cues[i].start else cues[i].end - cues[i].start + 2.0

/** Speech rate that fits durationS into slotS: clamp(d/slot, 1, max); max when slot <= 0. */
fun speedFor(durationS: Double, slotS: Double, maxSpeedup: Double): Float =
    if (slotS <= 0) maxSpeedup.toFloat() else (durationS / slotS).coerceIn(1.0, maxSpeedup).toFloat()
