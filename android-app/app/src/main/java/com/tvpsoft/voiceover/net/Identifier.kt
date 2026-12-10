package com.tvpsoft.voiceover.net

import com.tvpsoft.voiceover.core.guessMedia

/**
 * Which film or episode is playing. With an episode name from the player, Cinemeta's episode
 * list decides (a season pack holds every episode, and the most-progressed file may be an
 * earlier one); the server's file name then only helps rank subtitles.
 */
class Identifier(private val server: StremioServer, private val cinemeta: Cinemeta) {
    data class Result(val stremioId: String, val filename: String?)

    fun identify(title: String, subtitle: String?): Result? {
        val files = server.files(title)
        if (!subtitle.isNullOrBlank()) {
            val id = cinemeta.lookupByTitle(title, subtitle)
            if (id != null) {
                val parts = id.split(':')
                val file = if (parts.size == 3) files.firstOrNull {
                    val g = guessMedia(it)
                    g?.season == parts[1].toIntOrNull() && g?.episode == parts[2].toIntOrNull()
                } else files.firstOrNull()
                return Result(id, file)
            }
        }
        val file = files.firstOrNull()
        val id = file?.let(::guessMedia)?.let(cinemeta::lookup)
            ?: (if (subtitle.isNullOrBlank()) cinemeta.lookupByTitle(title, null) else cinemeta.movieNamed(title))
            ?: return null
        return Result(id, file)
    }
}
