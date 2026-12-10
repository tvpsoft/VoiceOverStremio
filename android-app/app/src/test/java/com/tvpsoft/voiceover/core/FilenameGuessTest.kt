package com.tvpsoft.voiceover.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FilenameGuessTest {
    @Test fun guess_episode() {
        assertEquals(MediaGuess("series", "Ghosts", 2021, 1, 1),
            guessMedia("Ghosts.2021.S01E01.1080p.BluRay.x265-RARBG[eztv.re].mp4"))
    }
    @Test fun guess_series_without_year() {
        assertEquals(MediaGuess("series", "The Office", null, 2, 3), guessMedia("The.Office.S02E03.1080p.BluRay.x264.mkv"))
    }
    @Test fun guess_movie() {
        assertEquals(MediaGuess("movie", "The Matrix", 1999, null, null), guessMedia("The.Matrix.1999.1080p.mkv"))
        assertEquals(MediaGuess("movie", "Parasite", 2019, null, null), guessMedia("Parasite.2019.720p.BluRay.x264.mkv"))
    }
    @Test fun guess_x_form() {
        assertEquals(MediaGuess("series", "Show Name", null, 2, 5), guessMedia("Show.Name.2x05.mkv"))
    }
    @Test fun guess_year_title_kept() {
        assertEquals(MediaGuess("movie", "2012", 2009, null, null), guessMedia("2012.2009.1080p.mkv"))
    }
    @Test fun guess_none() {
        assertNull(guessMedia(""))
        assertNull(guessMedia("S01E01.mkv"))
    }
}
