package com.tvpsoft.voiceover.speech

/** A Vietnamese TTS voice: its engine name and whether it needs the network. */
data class VoiceInfo(val name: String, val needsNetwork: Boolean)

/** One entry of the voice picker; name null is the engine's default Vietnamese voice. */
data class VoiceChoice(val name: String?, val label: String)

/**
 * Picker entries: "Mặc định", then on-device voices, then network ones. The same speaker in both
 * variants (vi-vn-x-vic-local / -network) keeps the same number.
 */
fun voiceChoices(voices: List<VoiceInfo>): List<VoiceChoice> {
    val base = { v: VoiceInfo -> v.name.removeSuffix("-local").removeSuffix("-network") }
    val number = voices.map(base).distinct().sorted().withIndex().associate { it.value to it.index + 1 }
    val sorted = voices.sortedWith(compareBy({ it.needsNetwork }, { it.name }))
    return listOf(VoiceChoice(null, "Mặc định")) + sorted.map {
        VoiceChoice(it.name, "Giọng ${number[base(it)]} (${if (it.needsNetwork) "qua mạng" else "trên máy"})")
    }
}
