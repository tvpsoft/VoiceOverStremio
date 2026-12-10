package com.tvpsoft.voiceover.net

import org.json.JSONObject

private fun words(s: String): List<String> =
    s.lowercase().split(Regex("[^\\p{L}\\p{N}]+")).filter { it.isNotEmpty() }

/**
 * The file Stremio's own streaming server is playing: among active torrents, the file with the
 * highest stream progress. With a title hint, only files whose name contains every title word
 * count, so an older torrent still listed is not taken for the film now playing.
 */
class StremioServer(private val http: Http, private val base: String = "http://127.0.0.1:11470") {
    fun currentFile(titleHint: String? = null): String? = files(titleHint).firstOrNull()

    /** Every matching file, most-progressed first; files without stats count as 0. Empty on error. */
    fun files(titleHint: String? = null): List<String> = try { scan(titleHint) } catch (e: Exception) { emptyList() }

    private fun scan(titleHint: String?): List<String> {
        val hint = titleHint?.let(::words).orEmpty()
        val found = mutableListOf<Pair<String, Double>>()
        val all = JSONObject(http.get("$base/stats.json") ?: return emptyList())
        for (hash in all.keys()) {
            val files = JSONObject(http.get("$base/$hash/stats.json") ?: continue).optJSONArray("files") ?: continue
            for (i in 0 until files.length()) {
                val name = files.getJSONObject(i).optString("name")
                if (hint.isNotEmpty() && !words(name).containsAll(hint)) continue
                val p = http.get("$base/$hash/$i/stats.json")?.let { JSONObject(it).optDouble("streamProgress", 0.0) } ?: 0.0
                found.add(name to if (p.isNaN()) 0.0 else p)
            }
        }
        return found.sortedByDescending { it.second }.map { it.first }
    }
}
