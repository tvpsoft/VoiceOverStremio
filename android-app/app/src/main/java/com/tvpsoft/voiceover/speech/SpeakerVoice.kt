package com.tvpsoft.voiceover.speech

import com.tvpsoft.voiceover.Engine
import com.tvpsoft.voiceover.core.Cue
import com.tvpsoft.voiceover.core.speedFor

/** Engine.Voice on top of Speaker: re-synthesizes faster (up to maxSpeedup) when a cue is too long. */
class SpeakerVoice(
    private val speaker: Speaker,
    private val baseRate: () -> Float,
    private val maxSpeedup: Double = 1.3,
) : Engine.Voice {
    private val prepared = HashMap<Int, Speaker.Prepared>()

    override suspend fun prepare(cue: Cue, slot: Double): Double? {
        val base = baseRate()
        var p = speaker.prepare(cue, base) ?: return null
        if (p.durationS > slot) {
            val speed = speedFor(p.durationS, slot, maxSpeedup)
            speaker.discard(p)
            p = speaker.prepare(cue, base * speed) ?: return null
        }
        prepared.put(cue.index, p)?.let(speaker::discard)
        return p.durationS
    }

    override fun play(cueIndex: Int) { prepared.remove(cueIndex)?.let(speaker::play) }
    override fun discard(cueIndex: Int) { prepared.remove(cueIndex)?.let(speaker::discard) }
    override fun stopAll() = speaker.stopAll()
}
