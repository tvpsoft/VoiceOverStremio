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
    fun currentFile(titleHint: String? = null): String? = try { scan(titleHint) } catch (e: Exception) { null }

    private fun scan(titleHint: String?): String? {
        val hint = titleHint?.let(::words).orEmpty()
        var best: String? = null
        var bestProgress = 0.0
        val all = JSONObject(http.get("$base/stats.json") ?: return null)
        for (hash in all.keys()) {
            val files = JSONObject(http.get("$base/$hash/stats.json") ?: continue).optJSONArray("files") ?: continue
            for (i in 0 until files.length()) {
                val name = files.getJSONObject(i).optString("name")
                if (hint.isNotEmpty() && !words(name).containsAll(hint)) continue
                val f = JSONObject(http.get("$base/$hash/$i/stats.json") ?: continue)
                val p = f.optDouble("streamProgress", 0.0)
                if (!p.isNaN() && p > bestProgress) { bestProgress = p; best = name }
            }
        }
        return best
    }
}
