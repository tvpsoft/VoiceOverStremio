package com.tvpsoft.voiceover.net

import com.tvpsoft.voiceover.core.Cue
import com.tvpsoft.voiceover.core.cleanCues
import com.tvpsoft.voiceover.core.decodeSubtitle
import com.tvpsoft.voiceover.core.parseSubtitles
import org.json.JSONObject

// Port of companion/src/voiceover/subs/fetch.py.
data class SubEntry(val id: String, val url: String, val releaseName: String, val fileName: String)

private val SPLIT = Regex("""[.\-_\s\[\]()]+""")
private val EXTENSIONS = setOf("srt", "vtt", "ass", "ssa", "sub", "mkv", "mp4", "avi", "m4v", "mov", "webm", "ts")

private fun stripExt(name: String): String {
    val dot = name.lastIndexOf('.')
    return if (dot >= 0 && name.substring(dot + 1).lowercase() in EXTENSIONS) name.substring(0, dot) else name
}

private fun tokens(name: String): Set<String> =
    SPLIT.split(stripExt(name).lowercase()).filter { it.isNotEmpty() }.toSet()

private fun group(name: String): String? {
    val stem = stripExt(name)
    if ('-' !in stem) return null
    return stem.substringAfterLast('-').trim().lowercase().ifEmpty { null }
}

/** Vietnamese entries ("vie") with a url; anything malformed gives an empty list. */
fun parseSubtitleList(json: String): List<SubEntry> = try {
    val arr = JSONObject(json).optJSONArray("subtitles")
    (0 until (arr?.length() ?: 0)).mapNotNull { i ->
        val o = arr!!.optJSONObject(i) ?: return@mapNotNull null
        val url = o.optString("url")
        if (o.optString("lang") != "vie" || url.isEmpty()) null
        else SubEntry(o.optString("id"), url, o.optString("movieReleaseName"), o.optString("subtitleFileName"))
    }
} catch (e: Exception) {
    emptyList()
}

/** Best match first: Jaccard on name tokens, +1 for the same release group. Stable on ties. */
fun rank(entries: List<SubEntry>, videoFilename: String): List<SubEntry> {
    val video = tokens(videoFilename)
    val videoGroup = group(videoFilename)
    fun score(e: SubEntry): Double {
        val t = tokens(e.releaseName) + tokens(e.fileName)
        val union = t + video
        var v = if (union.isEmpty()) 0.0 else (t intersect video).size.toDouble() / union.size
        if (videoGroup != null && (group(e.releaseName) ?: group(e.fileName)) == videoGroup) v += 1.0
        return v
    }
    return entries.sortedByDescending(::score)
}

/** Fetches and picks the first of the top 3 ranked subtitles that yields readable cues. */
class Subtitles(
    private val http: Http,
    private val base: String = "https://opensubtitles-v3.strem.io",
    private val bytes: (String) -> ByteArray?,
) {
    fun best(stremioId: String, kind: String, videoFilename: String?): Pair<SubEntry, List<Cue>>? {
        val list = parseSubtitleList(http.get("$base/subtitles/$kind/$stremioId.json") ?: return null)
        val ranked = if (videoFilename != null) rank(list, videoFilename) else list
        for (e in ranked.take(3)) {
            val cues = try {
                val data = bytes(e.url) ?: continue
                cleanCues(parseSubtitles(decodeSubtitle(data)))
            } catch (x: Exception) { continue } // one bad file must not lose the other candidates
            if (cues.isNotEmpty()) return e to cues
        }
        return null
    }
}
