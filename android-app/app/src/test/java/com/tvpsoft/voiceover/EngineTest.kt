package com.tvpsoft.voiceover

import com.tvpsoft.voiceover.core.Cue
import com.tvpsoft.voiceover.core.PlaybackSnapshot
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class EngineTest {
    private class FakeVoice : Engine.Voice {
        val played = mutableListOf<Int>()
        var stops = 0
        override suspend fun prepare(cue: Cue, slot: Double): Double? = 1.0
        override fun play(cueIndex: Int) { played.add(cueIndex) }
        override fun stopAll() { stops++ }
    }

    private val cues = listOf(Cue(0, 5.0, 6.0, "một"), Cue(1, 40.0, 41.0, "hai"))
    private val ident = Engine.Ident("tt1", "movie", "Film.2020.mkv", "Film")

    private fun TestScope.engine(
        voice: FakeVoice,
        notes: MutableList<String> = mutableListOf(),
        subtitleCalls: IntArray = IntArray(1),
        subs: List<Cue>? = cues,
    ) = Engine(
        scope = backgroundScope,
        identify = { _, _ -> ident },
        subtitles = { subtitleCalls[0]++; subs },
        voice = voice,
        notify = { notes.add(it) },
        now = { testScheduler.currentTime },
    )

    private fun TestScope.snap(playing: Boolean, posS: Double) =
        PlaybackSnapshot(playing, (posS * 1000).toLong(), testScheduler.currentTime, 1f)

    @Test fun engine_plays_cue_at_time() = runTest {
        val v = FakeVoice()
        val e = engine(v)
        e.onPlayback("Film", null, snap(true, 0.0))
        advanceTimeBy(4_800)
        assertEquals(emptyList<Int>(), v.played)
        advanceTimeBy(400)
        assertEquals(listOf(0), v.played)
    }

    @Test fun engine_reset_on_seek() = runTest {
        val v = FakeVoice()
        val e = engine(v)
        e.onPlayback("Film", null, snap(true, 0.0))
        advanceTimeBy(40_300)
        assertEquals(listOf(0, 1), v.played)
        val stopsBefore = v.stops
        e.onPlayback("Film", null, snap(true, 4.0)) // seek back to 4 s
        assertTrue(v.stops > stopsBefore)
        advanceTimeBy(1_300)
        assertEquals(listOf(0, 1, 0), v.played)
    }

    @Test fun engine_pause_stops_voice() = runTest {
        val v = FakeVoice()
        val e = engine(v)
        e.onPlayback("Film", null, snap(true, 4.0))
        advanceTimeBy(500)
        val stopsBefore = v.stops
        e.onPlayback("Film", null, snap(false, 4.5))
        assertTrue(v.stops > stopsBefore)
        advanceTimeBy(5_000)
        assertEquals(emptyList<Int>(), v.played)
        e.onPlayback("Film", null, snap(true, 4.5))
        advanceTimeBy(700)
        assertEquals(listOf(0), v.played)
    }

    @Test fun engine_no_subs_notifies_once() = runTest {
        val v = FakeVoice()
        val notes = mutableListOf<String>()
        val calls = IntArray(1)
        val e = engine(v, notes, calls, subs = null)
        repeat(3) { e.onPlayback("Film", null, snap(true, it.toDouble())); advanceTimeBy(200) }
        assertEquals(1, calls[0])
        assertEquals(1, notes.count { "Không tìm thấy phụ đề tiếng Việt" in it })
    }

    @Test fun engine_survives_failing_lookup() = runTest {
        val v = FakeVoice()
        val notes = mutableListOf<String>()
        val e = Engine(backgroundScope, { _, _ -> ident }, { throw IllegalStateException("boom") }, v,
            { notes.add(it) }, { testScheduler.currentTime })
        e.onPlayback("Film", null, snap(true, 0.0))
        advanceTimeBy(500)
        assertEquals(1, notes.count { "Không tìm thấy phụ đề tiếng Việt" in it })
    }

    @Test fun engine_failed_lookup_retried_after_stop() = runTest {
        val v = FakeVoice()
        val calls = IntArray(1)
        val e = engine(v, subtitleCalls = calls, subs = null)
        e.onPlayback("Film", null, snap(true, 0.0)); advanceTimeBy(200)
        e.stop()
        e.onPlayback("Film", null, snap(true, 0.0)); advanceTimeBy(200)
        assertEquals(2, calls[0])
    }

    @Test fun engine_failed_lookup_retried_after_ten_minutes() = runTest {
        val v = FakeVoice()
        val calls = IntArray(1)
        val e = engine(v, subtitleCalls = calls, subs = null)
        e.onPlayback("Film", null, snap(true, 0.0)); advanceTimeBy(200)
        e.onPlayback("Film", null, snap(true, 1.0)); advanceTimeBy(200)
        assertEquals(1, calls[0])
        advanceTimeBy(10 * 60_000L)
        e.onPlayback("Film", null, snap(true, 600.0)); advanceTimeBy(200)
        assertEquals(2, calls[0])
    }

    @Test fun engine_offline_says_so_and_retries_soon() = runTest {
        val v = FakeVoice()
        val notes = mutableListOf<String>()
        var calls = 0
        val e = Engine(backgroundScope, { _, _ -> calls++; throw java.io.IOException("offline") }, { cues }, v,
            { notes.add(it) }, { testScheduler.currentTime })
        e.onPlayback("Film", null, snap(true, 0.0)); advanceTimeBy(200)
        assertTrue(notes.last().contains("mạng"))
        advanceTimeBy(61_000)
        e.onPlayback("Film", null, snap(true, 61.0)); advanceTimeBy(200)
        assertEquals(2, calls)
    }

    @Test fun engine_discards_cue_ready_too_late() = runTest {
        val discarded = mutableListOf<Int>()
        val v = object : Engine.Voice {
            override suspend fun prepare(cue: Cue, slot: Double): Double? { if (cue.index == 0) kotlinx.coroutines.delay(8_000); return 1.0 }
            override fun play(cueIndex: Int) {}
            override fun stopAll() {}
            override fun discard(cueIndex: Int) { discarded.add(cueIndex) }
        }
        val e = Engine(backgroundScope, { _, _ -> ident }, { cues }, v, {}, { testScheduler.currentTime })
        e.onPlayback("Film", null, snap(true, 0.0))
        advanceTimeBy(9_000)
        assertEquals(listOf(0), discarded)
    }

    @Test fun engine_voice_busy_in_media_time_at_double_speed() = runTest {
        val v = FakeVoice() // every clip lasts 1 s of real time = 2 s of film at 2x
        val e = Engine(backgroundScope, { _, _ -> ident }, { listOf(Cue(0, 5.0, 6.0, "một"), Cue(1, 6.0, 7.0, "hai")) }, v,
            {}, { testScheduler.currentTime })
        e.onPlayback("Film", null, PlaybackSnapshot(true, 0, testScheduler.currentTime, 2f))
        advanceTimeBy(3_200) // film at 6.4 s: first clip still speaking until 7.0
        assertEquals(listOf(0), v.played)
        advanceTimeBy(500)   // film at 7.4 s
        assertEquals(listOf(0, 1), v.played)
    }

    @Test fun engine_new_episode_reloads() = runTest {
        val v = FakeVoice()
        val calls = IntArray(1)
        val e = engine(v, subtitleCalls = calls)
        e.onPlayback("Film", "Tập 1", snap(true, 0.0))
        advanceTimeBy(200)
        e.onPlayback("Film", "Tập 2", snap(true, 0.0))
        advanceTimeBy(200)
        assertEquals(2, calls[0])
    }

    @Test fun engine_stop_releases() = runTest {
        val v = FakeVoice()
        val e = engine(v)
        e.onPlayback("Film", null, snap(true, 0.0))
        advanceTimeBy(1_000)
        val stopsBefore = v.stops
        e.stop()
        assertTrue(v.stops > stopsBefore)
        advanceTimeBy(10_000)
        assertEquals(emptyList<Int>(), v.played)
    }
}
