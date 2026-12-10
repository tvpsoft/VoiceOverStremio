package com.tvpsoft.voiceover

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PlayerChoiceTest {
    private fun pick(vararg s: Pair<String, Boolean>) = choosePlayer(s.toList(), { it.first }, { it.second })?.first

    @Test fun stremio_first() = assertEquals("com.stremio.one", pick("org.videolan.vlc" to true, "com.stremio.one" to false))
    @Test fun music_apps_ignored() = assertNull(pick("com.spotify.music" to true, "com.google.android.youtube" to true))
    @Test fun known_video_player_when_playing() = assertEquals("org.videolan.vlc", pick("com.spotify.music" to true, "org.videolan.vlc" to true))
}
