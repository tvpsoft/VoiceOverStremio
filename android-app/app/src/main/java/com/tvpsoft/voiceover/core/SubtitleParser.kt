package com.tvpsoft.voiceover.core

import java.nio.ByteBuffer
import java.nio.charset.CharacterCodingException
import java.nio.charset.Charset
import java.nio.charset.CodingErrorAction
import java.text.Normalizer

/** Subtitle bytes to text: UTF-8 (BOM stripped) when valid, else windows-1258; then NFC. */
fun decodeSubtitle(bytes: ByteArray): String {
    var data = bytes
    if (data.size >= 3 && data[0] == 0xEF.toByte() && data[1] == 0xBB.toByte() && data[2] == 0xBF.toByte()) {
        data = data.copyOfRange(3, data.size)
    }
    val text = try {
        Charsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(data)).toString()
    } catch (e: CharacterCodingException) {
        // Vietnamese legacy encoding; ISO-8859-1 never fails, for a device without windows-1258.
        val legacy = try { Charset.forName("windows-1258") } catch (x: Exception) { Charsets.ISO_8859_1 }
        String(data, legacy)
    }
    return Normalizer.normalize(text, Normalizer.Form.NFC)
}

private val TIMING = Regex("""((?:\d+:)?\d{1,2}:\d{2}[,.]\d{1,3})\s*-->\s*((?:\d+:)?\d{1,2}:\d{2}[,.]\d{1,3})""")

private fun seconds(stamp: String): Double {
    val (clock, frac) = stamp.split(',', '.')
    val parts = clock.split(':').map { it.toDouble() }
    val whole = parts.fold(0.0) { acc, p -> acc * 60 + p }
    return whole + frac.padEnd(3, '0').toDouble() / 1000.0
}

/** SRT and WebVTT cues, sorted by start and re-indexed. Other formats give an empty list. */
fun parseSubtitles(text: String): List<Cue> {
    val lines = text.replace("\r\n", "\n").replace('\r', '\n').split('\n')
    val raw = mutableListOf<Triple<Double, Double, String>>()
    var i = 0
    while (i < lines.size) {
        val m = TIMING.find(lines[i])
        if (m == null) { i++; continue }
        val body = mutableListOf<String>()
        i++
        while (i < lines.size && lines[i].isNotBlank()) { body.add(lines[i]); i++ }
        raw.add(Triple(seconds(m.groupValues[1]), seconds(m.groupValues[2]), body.joinToString("\n")))
    }
    return raw.sortedBy { it.first }.mapIndexed { idx, (s, e, t) -> Cue(idx, s, e, t) }
}
