package com.tvpsoft.voiceover.net

import com.tvpsoft.voiceover.core.MediaGuess
import java.net.URLEncoder
import org.json.JSONArray
import org.json.JSONObject

/** Stremio ids from Cinemeta: "tt…" for a film, "tt…:season:episode" for an episode. */
class Cinemeta(private val http: Http, private val base: String = "https://v3-cinemeta.strem.io") {
    private fun search(kind: String, title: String): JSONArray? {
        val q = URLEncoder.encode(title, "UTF-8").replace("+", "%20")
        val body = http.get("$base/catalog/$kind/top/search=$q.json") ?: return null
        return try { JSONObject(body).optJSONArray("metas") } catch (e: Exception) { null }
    }

    /** Port of identify/media.py lookup_stremio_id. */
    fun lookup(g: MediaGuess): String? {
        val metas = search(g.kind, g.title) ?: return null
        if (metas.length() == 0) return null
        var chosen = metas.getJSONObject(0)
        if (g.year != null) {
            for (i in 0 until metas.length()) {
                val m = metas.getJSONObject(i)
                if (m.optString("releaseInfo").startsWith(g.year.toString())) { chosen = m; break }
            }
        }
        val id = chosen.optString("id").ifEmpty { return null }
        return if (g.kind == "series" && g.season != null && g.episode != null) "$id:${g.season}:${g.episode}" else id
    }

    /** The film whose name is exactly this title (case aside), or null. */
    fun movieNamed(title: String): String? {
        val metas = search("movie", title) ?: return null
        for (i in 0 until metas.length()) {
            val m = metas.getJSONObject(i)
            if (m.optString("name").equals(title.trim(), ignoreCase = true)) return m.optString("id").ifEmpty { null }
        }
        return null
    }

    /**
     * From the player's title and subtitle: with a subtitle, the first of the top 3 series whose
     * episode name equals it; without, the top film.
     */
    fun lookupByTitle(title: String, subtitle: String?): String? {
        if (subtitle.isNullOrBlank()) return lookup(MediaGuess("movie", title, null, null, null))
        val metas = search("series", title) ?: return null
        for (i in 0 until minOf(3, metas.length())) {
            val id = metas.getJSONObject(i).optString("id").ifEmpty { continue }
            val videos = try {
                JSONObject(http.get("$base/meta/series/$id.json") ?: continue).getJSONObject("meta").optJSONArray("videos")
            } catch (e: Exception) { null } ?: continue
            for (j in 0 until videos.length()) {
                val v = videos.getJSONObject(j)
                if (v.optString("name").equals(subtitle.trim(), ignoreCase = true) && v.has("season") && v.has("episode")) {
                    return "$id:${v.getInt("season")}:${v.getInt("episode")}"
                }
            }
        }
        return null
    }
}
