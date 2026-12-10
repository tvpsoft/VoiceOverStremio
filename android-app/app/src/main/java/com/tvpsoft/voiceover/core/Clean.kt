package com.tvpsoft.voiceover.core

import java.text.Normalizer

// Port of companion/src/voiceover/subs/clean.py: keep the rules identical.
private val TAGS = Regex("""\{[^}]*\}|<[^>]*>""")
private val ANNOT = Regex("""\[[^\]]*\]|\([^)]*\)""")
private val CREDIT = Regex(
    """^(?:(?:phụ đề|phu de|dịch|biên dịch|người dịch|phim|timing|encode)\s*:""" +
        """|(?:translator|reviewer|transcriber)\s*:""" +
        """|(?:sub(?:bed)? by|translated by)\b)""",
    RegexOption.IGNORE_CASE,
)
// Letters only (Python's [^\W\d_]); spelled with \p{L}\p{M} because Android's ICU regex has no (?U).
private val SPEAKER = Regex("""^([\p{L}\p{M}]+(?: [\p{L}\p{M}]+){0,2})\s*:\s*(\S.*)$""")
private const val MUSIC = "♪♫♬"

/** Python's str.isupper(): has a cased letter and no lowercase one. */
private fun isUpper(s: String): Boolean =
    s.any { it.isUpperCase() || it.isLowerCase() } && s.none { it.isLowerCase() }

private fun cleanLine(raw: String): String? {
    var line = raw.trim()
    if (line.any { it in MUSIC }) return null
    line = ANNOT.replace(line, " ").trim()
    line = line.replace(Regex("^-+\\s*"), "")
    if (CREDIT.containsMatchIn(line)) return null // anchored with ^
    val m = SPEAKER.find(line)
    if (m != null && isUpper(m.groupValues[1])) line = m.groupValues[2]
    line = line.replace(Regex("\\s+"), " ").trim()
    if (line.none { it.isLetterOrDigit() }) return null
    return line
}

/** Cue text ready to speak, or null when it should not be read. */
fun cleanText(text: String): String? {
    val nfc = TAGS.replace(Normalizer.normalize(text, Normalizer.Form.NFC), "")
    val kept = nfc.lines().mapNotNull { cleanLine(it) }
    return if (kept.isEmpty()) null else kept.joinToString(" ")
}

/** Cleaned cues, unreadable ones dropped, re-indexed from 0. */
fun cleanCues(cues: List<Cue>): List<Cue> {
    val out = mutableListOf<Cue>()
    for (c in cues) {
        val t = cleanText(c.text) ?: continue
        out.add(c.copy(index = out.size, text = t))
    }
    return out
}
