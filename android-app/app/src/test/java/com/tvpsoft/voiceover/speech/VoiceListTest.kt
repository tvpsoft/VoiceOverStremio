package com.tvpsoft.voiceover.speech

import org.junit.Assert.assertEquals
import org.junit.Test

class VoiceListTest {
    @Test fun default_first_then_on_device_voices_then_network() {
        val got = voiceChoices(listOf(
            VoiceInfo("vi-vn-x-vic-network", true),
            VoiceInfo("vi-vn-x-gft-local", false),
            VoiceInfo("vi-vn-x-vic-local", false),
        ))
        assertEquals(listOf(null, "vi-vn-x-gft-local", "vi-vn-x-vic-local", "vi-vn-x-vic-network"), got.map { it.name })
        assertEquals(listOf("Mặc định", "Giọng 1 (trên máy)", "Giọng 2 (trên máy)", "Giọng 2 (qua mạng)"), got.map { it.label })
    }

    @Test fun only_default_when_no_voices() {
        assertEquals(listOf("Mặc định"), voiceChoices(emptyList()).map { it.label })
    }
}
