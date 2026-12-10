package com.tvpsoft.voiceover.core

/** What a release filename says about the film (a light port of guessit's use in identify/media.py). */
data class MediaGuess(val kind: String, val title: String, val year: Int?, val season: Int?, val episode: Int?)

private val EXTS = setOf("mkv", "mp4", "avi", "mov", "m4v", "webm", "ts", "wmv")
private val SXXEYY = Regex("""(?i)\bS(\d{1,2})E(\d{1,3})""")
private val NXNN = Regex("""(?<!\d)(\d{1,2})x(\d{2})(?!\d)""")
private val YEAR = Regex("""(?<!\d)(19\d\d|20\d\d)(?!\d)""")

fun guessMedia(filename: String): MediaGuess? {
    var name = filename.trim()
    val dot = name.lastIndexOf('.')
    if (dot > 0 && name.substring(dot + 1).lowercase() in EXTS) name = name.substring(0, dot)
    val ep = SXXEYY.find(name) ?: NXNN.find(name)
    val year = YEAR.findAll(name).firstOrNull { it.range.first > 0 }
    val cut = listOfNotNull(ep?.range?.first, year?.range?.first).minOrNull() ?: name.length
    val title = name.substring(0, cut).replace('.', ' ').replace('_', ' ')
        .trim(' ', '-', '(', '[').replace(Regex("\\s+"), " ")
    if (title.isEmpty()) return null
    val y = year?.groupValues?.get(1)?.toInt()
    return if (ep != null) {
        MediaGuess("series", title, y, ep.groupValues[1].toInt(), ep.groupValues[2].toInt())
    } else {
        MediaGuess("movie", title, y, null, null)
    }
}
