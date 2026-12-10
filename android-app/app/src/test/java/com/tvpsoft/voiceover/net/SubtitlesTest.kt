package com.tvpsoft.voiceover.net

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SubtitlesTest {
    private val os = "https://opensubtitles-v3.strem.io"
    private val list = """{"subtitles":[
        {"id":"1","url":"https://s/1.srt","lang":"eng","movieReleaseName":"Parasite.2019.720p.BluRay.x264-REGRET"},
        {"id":"2","url":"https://s/2.srt","lang":"vie","movieReleaseName":"Parasite.2019.WEB"},
        {"id":"3","url":"https://s/3.srt","lang":"vie","movieReleaseName":"Parasite.2019.720p.BluRay.x264-REGRET"},
        {"id":"4","lang":"vie"}]}"""

    @Test fun list_filters_language() {
        assertEquals(listOf("2", "3"), parseSubtitleList(list).map { it.id })
        assertEquals(emptyList<SubEntry>(), parseSubtitleList("<html>"))
    }

    @Test fun rank_prefers_group_and_tokens() {
        val ranked = rank(parseSubtitleList(list), "Parasite.2019.720p.BluRay.x264-REGRET.mkv")
        assertEquals("3", ranked[0].id)
    }

    @Test fun rank_stable_when_tie() {
        val e = listOf("a", "b", "c").map { SubEntry(it, "u", "Foo Bar", "") }
        assertEquals(listOf("a", "b", "c"), rank(e, "Foo.Bar.mkv").map { it.id })
    }

    @Test fun rank_release_group_is_case_insensitive() {
        val matching = SubEntry("m", "u", "Other.Name-regret", "")
        val other = SubEntry("o", "u", "Parasite.2019.720p.BluRay.x264", "")
        assertEquals("m", rank(listOf(other, matching), "Parasite.2019.720p.BluRay.x264-REGRET.mkv")[0].id)
    }

    private val srt = "1\n00:00:01,000 --> 00:00:02,000\nXin chào\n".toByteArray()

    @Test fun best_skips_unparsable_entry() {
        val http = FakeHttp(mapOf("$os/subtitles/movie/tt1.json" to list))
        val files = mapOf("https://s/3.srt" to "garbage".toByteArray(), "https://s/2.srt" to srt)
        val got = Subtitles(http) { files[it] }.best("tt1", "movie", "Parasite.2019.720p.BluRay.x264-REGRET.mkv")
        assertEquals("2", got!!.first.id)
        assertEquals("Xin chào", got.second.single().text)
    }

    @Test fun best_survives_entry_that_throws() {
        val http = FakeHttp(mapOf("$os/subtitles/movie/tt1.json" to list))
        val got = Subtitles(http) { if (it == "https://s/3.srt") throw IllegalStateException("bad") else srt }
            .best("tt1", "movie", "Parasite.2019.720p.BluRay.x264-REGRET.mkv")
        assertEquals("2", got!!.first.id)
    }

    @Test fun best_series_url_and_none() {
        val http = FakeHttp(mapOf("$os/subtitles/series/tt1:2:3.json" to """{"subtitles":[]}"""))
        assertNull(Subtitles(http) { null }.best("tt1:2:3", "series", null))
        assertEquals(listOf("$os/subtitles/series/tt1:2:3.json"), http.asked)
    }
}
