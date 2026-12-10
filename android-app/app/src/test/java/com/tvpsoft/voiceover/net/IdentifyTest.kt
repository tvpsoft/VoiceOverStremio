package com.tvpsoft.voiceover.net

import com.tvpsoft.voiceover.core.MediaGuess
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class IdentifyTest {
    private val hash = "bad9fae0bc418b8ee9f0a0b4caacb8493899506d"
    private val server = "http://127.0.0.1:11470"

    private fun serverPages(): Map<String, String> {
        val pages = mutableMapOf(
            "$server/stats.json" to fixture("server_stats_all.json"),
            "$server/$hash/stats.json" to fixture("server_stats_hash.json"),
        )
        for (i in 0..3) pages["$server/$hash/$i/stats.json"] = fixture("server_stats_file$i.json")
        return pages
    }

    @Test fun current_file_picks_highest_progress() {
        assertEquals("Ghosts.2021.S01E01.1080p.BluRay.x265-RARBG[eztv.re].mp4",
            StremioServer(FakeHttp(serverPages())).currentFile())
    }

    @Test fun current_file_must_match_title_hint() {
        assertEquals("Ghosts.2021.S01E01.1080p.BluRay.x265-RARBG[eztv.re].mp4",
            StremioServer(FakeHttp(serverPages())).currentFile("Ghosts"))
        // An older torrent still listed by the server must not be taken for the film now playing.
        assertNull(StremioServer(FakeHttp(serverPages())).currentFile("The Matrix"))
    }

    @Test fun current_file_none_when_no_torrents() {
        assertNull(StremioServer(FakeHttp(mapOf("$server/stats.json" to "{}"))).currentFile())
    }

    @Test fun current_file_none_when_server_down() {
        assertNull(StremioServer(FakeHttp(emptyMap())).currentFile())
    }

    private val cine = "https://v3-cinemeta.strem.io"
    private val office = """{"metas":[{"id":"tt0290978","name":"The Office","releaseInfo":"2001"},{"id":"tt0386676","name":"The Office","releaseInfo":"2005-2013"}]}"""

    @Test fun lookup_series_builds_episode_id() {
        val http = FakeHttp(mapOf("$cine/catalog/series/top/search=The%20Office.json" to office))
        assertEquals("tt0290978:2:3", Cinemeta(http).lookup(MediaGuess("series", "The Office", null, 2, 3)))
    }

    @Test fun lookup_prefers_year_match() {
        val http = FakeHttp(mapOf("$cine/catalog/series/top/search=The%20Office.json" to office))
        assertEquals("tt0386676:2:3", Cinemeta(http).lookup(MediaGuess("series", "The Office", 2005, 2, 3)))
    }

    @Test fun lookup_movie_bare_id_and_none() {
        val http = FakeHttp(mapOf("$cine/catalog/movie/top/search=The%20Office.json" to office,
            "$cine/catalog/movie/top/search=Zzz.json" to """{"metas":[]}"""))
        assertEquals("tt0290978", Cinemeta(http).lookup(MediaGuess("movie", "The Office", 2001, null, null)))
        assertNull(Cinemeta(http).lookup(MediaGuess("movie", "Zzz", null, null, null)))
        assertNull(Cinemeta(FakeHttp(emptyMap())).lookup(MediaGuess("movie", "Zzz", null, null, null)))
    }

    @Test fun episode_from_title_matches_name() {
        val http = FakeHttp(mapOf(
            "$cine/catalog/series/top/search=Ghosts.json" to fixture("cinemeta_search_ghosts.json"),
            "$cine/meta/series/tt11379026.json" to fixture("cinemeta_meta_ghosts.json"),
        ))
        assertEquals("tt11379026:1:1", Cinemeta(http).lookupByTitle("Ghosts", "pilot"))
    }

    @Test fun episode_from_title_tries_next_candidate() {
        val http = FakeHttp(mapOf(
            "$cine/catalog/series/top/search=Ghosts.json" to fixture("cinemeta_search_ghosts.json"),
            "$cine/meta/series/tt11379026.json" to """{"meta":{"videos":[{"name":"Other","season":1,"episode":1}]}}""",
            "$cine/meta/series/tt8594324.json" to """{"meta":{"videos":[{"name":"Pilot","season":1,"episode":1}]}}""",
        ))
        assertEquals("tt8594324:1:1", Cinemeta(http).lookupByTitle("Ghosts", "Pilot"))
    }

    @Test fun title_without_subtitle_is_movie() {
        val http = FakeHttp(mapOf("$cine/catalog/movie/top/search=The%20Office.json" to office))
        assertEquals("tt0290978", Cinemeta(http).lookupByTitle("The Office", null))
        assertTrue(http.asked.all { "/movie/" in it })
    }
}

class IdentifierTest {
    private val hash = "bad9fae0bc418b8ee9f0a0b4caacb8493899506d"
    private val server = "http://127.0.0.1:11470"
    private val cine = "https://v3-cinemeta.strem.io"

    private fun http(): FakeHttp {
        val pages = mutableMapOf(
            "$server/stats.json" to fixture("server_stats_all.json"),
            "$server/$hash/stats.json" to fixture("server_stats_hash.json"),
            "$cine/catalog/series/top/search=Ghosts.json" to fixture("cinemeta_search_ghosts.json"),
            "$cine/meta/series/tt11379026.json" to fixture("cinemeta_meta_ghosts.json"),
        )
        for (i in 0..3) pages["$server/$hash/$i/stats.json"] = fixture("server_stats_file$i.json")
        return FakeHttp(pages)
    }

    private fun identifier(h: FakeHttp) = Identifier(StremioServer(h), Cinemeta(h))

    @Test fun season_pack_follows_episode_name_not_progress() {
        // E01 has the most progress in the pack, but the player says episode "Hello!" (S01E02).
        val r = identifier(http()).identify("Ghosts", "Hello!")!!
        assertEquals("tt11379026:1:2", r.stremioId)
        assertEquals("Ghosts.2021.S01E02.1080p.BluRay.x265-RARBG[eztv.re].mp4", r.filename)
    }

    @Test fun episode_name_unknown_falls_back_to_file() {
        val r = identifier(http()).identify("Ghosts", "Không có tập này")!!
        assertEquals("tt11379026:1:1", r.stremioId)
        assertEquals("Ghosts.2021.S01E01.1080p.BluRay.x265-RARBG[eztv.re].mp4", r.filename)
    }

    @Test fun movie_with_player_subtitle_falls_back_to_exact_movie() {
        val h = FakeHttp(mapOf(
            "$cine/catalog/series/top/search=Parasite.json" to "{\"metas\":[]}",
            "$cine/catalog/movie/top/search=Parasite.json" to "{\"metas\":[{\"id\":\"tt6751668\",\"name\":\"Parasite\"}]}",
        ))
        assertEquals("tt6751668", identifier(h).identify("Parasite", "Bong Joon Ho")!!.stremioId)
    }

    @Test fun series_with_unknown_episode_not_taken_for_other_movie() {
        val h = FakeHttp(mapOf(
            "$cine/catalog/series/top/search=Ghosts.json" to fixture("cinemeta_search_ghosts.json"),
            "$cine/meta/series/tt11379026.json" to fixture("cinemeta_meta_ghosts.json"),
            "$cine/catalog/movie/top/search=Ghosts.json" to "{\"metas\":[{\"id\":\"tt9\",\"name\":\"Ghosts of Mars\"}]}",
        ))
        assertNull(identifier(h).identify("Ghosts", "Tập không có"))
    }

    @Test fun server_down_uses_title() {
        val h = FakeHttp(mapOf(
            "$cine/catalog/series/top/search=Ghosts.json" to fixture("cinemeta_search_ghosts.json"),
            "$cine/meta/series/tt11379026.json" to fixture("cinemeta_meta_ghosts.json"),
        ))
        val r = identifier(h).identify("Ghosts", "Pilot")!!
        assertEquals("tt11379026:1:1", r.stremioId)
        assertNull(r.filename)
    }
}
