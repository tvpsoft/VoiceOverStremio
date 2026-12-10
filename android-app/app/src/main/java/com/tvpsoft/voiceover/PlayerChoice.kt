package com.tvpsoft.voiceover

/** Video players the app follows; music apps and browsers never start a voice-over. */
val VIDEO_PLAYERS = listOf("com.stremio.one", "org.videolan.vlc", "is.xyz.mpv")

/** Stremio's session if there is one, else a playing session of another known video player. */
fun <T> choosePlayer(sessions: List<T>, pkg: (T) -> String, playing: (T) -> Boolean): T? =
    sessions.firstOrNull { pkg(it) == VIDEO_PLAYERS[0] }
        ?: sessions.firstOrNull { pkg(it) in VIDEO_PLAYERS && playing(it) }
