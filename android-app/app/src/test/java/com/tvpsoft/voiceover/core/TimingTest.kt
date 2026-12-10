package com.tvpsoft.voiceover.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TimingTest {
    private fun cue(i: Int, start: Double) = Cue(i, start, start + 2, "c$i")
    private fun readyAll(d: Double = 1.0): (Int) -> Double? = { d }
    private fun play(i: Int) = Decision(i, true)
    private fun skip(i: Int) = Decision(i, false)

    @Test fun clock_speed_zero_while_playing_counts_as_normal() {
        assertEquals(12.0, PlaybackSnapshot(true, 10_000, 1_000, 0f).positionAt(3_000), 1e-9)
    }

    @Test fun planner_plays_due_cue() {
        assertEquals(listOf(play(0)), Planner(listOf(cue(0, 10.0)), 2.0).tick(10.0, 0.0, readyAll()))
    }

    @Test fun planner_skips_not_ready() {
        assertEquals(listOf(skip(0)), Planner(listOf(cue(0, 10.0)), 2.0).tick(10.0, 0.0) { null })
    }

    @Test fun planner_skips_late_cue() {
        assertEquals(listOf(skip(0)), Planner(listOf(cue(0, 10.0)), 2.0).tick(12.5, 0.0, readyAll()))
    }

    @Test fun planner_waits_for_voice_then_skips_past_lag() {
        val p = Planner(listOf(cue(0, 10.5)), 2.0)
        assertEquals(emptyList<Decision>(), p.tick(10.6, 11.0, readyAll()))
        assertEquals(listOf(play(0)), p.tick(11.0, 11.0, readyAll()))
        assertEquals(listOf(skip(0)), Planner(listOf(cue(0, 10.5)), 2.0).tick(10.6, 13.0, readyAll()))
    }

    @Test fun planner_next_due() {
        val p = Planner(listOf(cue(0, 10.0)), 2.0)
        assertEquals(10.0, p.nextDue()!!, 1e-9)
        p.tick(10.0, 0.0, readyAll())
        assertNull(p.nextDue())
    }

    @Test fun planner_reset_backward() {
        val cues = listOf(60.0, 70.0, 80.0, 90.0, 100.0, 110.0).mapIndexed { i, s -> cue(i, s) }
        val p = Planner(cues, 2.0)
        p.reset(100.0)
        assertEquals(listOf(4), p.tick(100.1, 0.0, readyAll()).map { it.cueIndex })
        p.reset(50.0)
        assertEquals(60.0, p.nextDue()!!, 1e-9)
        assertEquals(listOf(skip(0), play(1)), p.tick(70.0, 0.0, readyAll()))
    }

    @Test fun planner_overlapping_cues() {
        val p = Planner(listOf(cue(0, 10.0), cue(1, 10.0)), 2.0)
        assertEquals(listOf(play(0)), p.tick(10.0, 0.0, readyAll(1.5)))
        assertEquals(listOf(play(1)), p.tick(11.5, 11.5, readyAll(1.0)))
        val q = Planner(listOf(cue(0, 10.0), cue(1, 10.0)), 2.0)
        assertEquals(listOf(play(0), skip(1)), q.tick(10.0, 0.0, readyAll(5.0)))
    }

    @Test fun slot_last_cue_gets_duration_plus_2() {
        val cues = listOf(Cue(1, 1.0, 2.0, "a"), Cue(2, 4.0, 5.5, "b"))
        assertEquals(3.0, slotFor(cues, 0), 1e-9)
        assertEquals(3.5, slotFor(cues, 1), 1e-9)
    }

    @Test fun speed_clamped() {
        assertEquals(1.0f, speedFor(1.0, 2.0, 1.3), 1e-6f)
        assertEquals(1.2f, speedFor(2.4, 2.0, 1.3), 1e-6f)
        assertEquals(1.3f, speedFor(4.0, 2.0, 1.3), 1e-6f)
        assertEquals(1.3f, speedFor(1.0, 0.0, 1.3), 1e-6f)
    }

    @Test fun clock_extrapolates_only_when_playing() {
        val playing = PlaybackSnapshot(true, 10_000, 1_000, 1.5f)
        assertEquals(13.0, playing.positionAt(3_000), 1e-9)
        val paused = PlaybackSnapshot(false, 10_000, 1_000, 1.0f)
        assertEquals(10.0, paused.positionAt(9_000), 1e-9)
    }
}
