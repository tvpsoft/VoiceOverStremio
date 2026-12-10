package com.tvpsoft.voiceover

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ServiceGateTest {
    @Test fun stop_before_foreground_waits_for_foreground() {
        val g = ServiceGate()
        assertTrue(g.start())
        assertFalse(g.stop())        // not foreground yet: must not stopService now
        assertTrue(g.onForeground()) // service stops itself right after startForeground
    }

    @Test fun start_twice_starts_once() {
        val g = ServiceGate()
        assertTrue(g.start())
        assertFalse(g.start())
        assertFalse(g.onForeground())
        assertTrue(g.stop())
    }

    @Test fun failed_start_can_start_again() {
        val g = ServiceGate()
        assertTrue(g.start())
        g.onGone() // startForeground threw, service gone
        assertTrue(g.start())
    }
}
