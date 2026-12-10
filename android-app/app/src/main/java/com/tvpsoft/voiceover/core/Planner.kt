package com.tvpsoft.voiceover.core

/** Play or skip a cue (by its index). */
data class Decision(val cueIndex: Int, val play: Boolean)

/** Port of companion/src/voiceover/planner.py (sub_delay is always 0 here). Cues sorted by start. */
class Planner(private val cues: List<Cue>, private val maxLagS: Double) {
    private var cursor = 0

    /** Cursor to the first cue starting at or after mediaTime (forward or backward seek). */
    fun reset(mediaTime: Double) {
        cursor = cues.indexOfFirst { it.start >= mediaTime }.let { if (it < 0) cues.size else it }
    }

    /** Decisions for cues due at time t. ready(index) gives the clip length, or null if not ready. */
    fun tick(t: Double, voiceFreeAt: Double, ready: (Int) -> Double?): List<Decision> {
        val out = mutableListOf<Decision>()
        var free = voiceFreeAt
        while (cursor < cues.size) {
            val cue = cues[cursor]
            if (cue.start > t) break
            val d = ready(cue.index)
            if (d == null || t - cue.start > maxLagS) {
                out.add(Decision(cue.index, false))
            } else if (free > t) {
                if (free - cue.start > maxLagS) out.add(Decision(cue.index, false)) else break
            } else {
                out.add(Decision(cue.index, true))
                free = t + d
            }
            cursor++
        }
        return out
    }

    fun nextDue(): Double? = cues.getOrNull(cursor)?.start

    /** Cue indexes not yet handled, in order (for preparing ahead). */
    fun upcoming(n: Int): List<Cue> = cues.subList(cursor, minOf(cues.size, cursor + n))
}
