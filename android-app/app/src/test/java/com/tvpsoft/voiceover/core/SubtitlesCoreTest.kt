package com.tvpsoft.voiceover.core

import java.nio.charset.Charset
import java.text.Normalizer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SubtitlesCoreTest {
    private val srt = "1\r\n00:00:01,000 --> 00:00:02,000\r\nXin chào\r\nbạn\r\n\r\n2\r\n00:00:03,500 --> 00:00:04,000\r\nTạm biệt\r\n"

    @Test fun parse_srt_basic() {
        val cues = parseSubtitles(srt)
        assertEquals(listOf(1.0, 3.5), cues.map { it.start })
        assertEquals("Xin chào\nbạn", cues[0].text)
        assertEquals(listOf(0, 1), cues.map { it.index })
    }

    @Test fun parse_vtt_without_hours() {
        val cues = parseSubtitles("WEBVTT\n\n00:01.000 --> 00:02.500 align:start\nMột\n")
        assertEquals(1, cues.size)
        assertEquals(1.0, cues[0].start, 1e-9)
        assertEquals(2.5, cues[0].end, 1e-9)
    }

    @Test fun parse_unsorted_is_sorted() {
        val cues = parseSubtitles("1\n00:00:05,000 --> 00:00:06,000\nB\n\n2\n00:00:01,000 --> 00:00:02,000\nA\n")
        assertEquals(listOf("A", "B"), cues.map { it.text })
        assertEquals(listOf(0, 1), cues.map { it.index })
    }

    @Test fun parse_ass_unsupported_is_empty() {
        assertEquals(emptyList<Cue>(), parseSubtitles("[Script Info]\nTitle: x\n"))
    }

    @Test fun parse_cp1258() {
        val bytes = "Xin chào".toByteArray(Charset.forName("windows-1258"))
        assertEquals("Xin chào", decodeSubtitle(bytes))
    }

    @Test fun parse_bom() {
        val bytes = byteArrayOf(0xEF.toByte(), 0xBB.toByte(), 0xBF.toByte()) + "Chào".toByteArray()
        assertEquals("Chào", decodeSubtitle(bytes))
    }

    @Test fun decode_is_nfc() {
        val nfd = Normalizer.normalize("Đi thôi", Normalizer.Form.NFD).toByteArray()
        assertEquals("Đi thôi", decodeSubtitle(nfd))
    }

    @Test fun clean_drops_music_tags_credits() {
        assertEquals("Chạy đi!", cleanText("<i>Chạy đi!</i>"))
        assertEquals("Ở đây", cleanText("{\\an8}Ở đây"))
        assertNull(cleanText("♪ la la ♪"))
        assertNull(cleanText("[tiếng nhạc]"))
        assertEquals("Thật à?", cleanText("(cười) Thật à?"))
        assertEquals("Đi thôi", cleanText("JOHN: Đi thôi"))
        assertEquals("John: hi", cleanText("John: hi"))
        assertEquals("Anh à? Gì?", cleanText("- Anh à?\n- Gì?"))
        assertEquals("Lưu ý: cẩn thận", cleanText("Lưu ý: cẩn thận"))
        assertNull(cleanText("PHIM: KÝ SINH TRÙNG 2019\nPHỤ ĐỀ: YuWeiSub"))
        assertNull(cleanText("Dịch: abc"))
        assertNull(cleanText("Sub by XYZ"))
        assertNull(cleanText("  ...  "))
        assertEquals("Phim - hay quá", cleanText("Phim - hay quá"))
        assertNull(cleanText("- Phụ đề: x"))
        assertEquals("Anh à?", cleanText("- Anh à?\n- Dịch: abc"))
        assertNull(cleanText("Translator: Hồng Khánh Lê\nReviewer: Thuc Huan Ha"))
    }

    @Test fun clean_handles_nfd_input() {
        val nfd = { s: String -> Normalizer.normalize(s, Normalizer.Form.NFD) }
        assertNull(cleanText(nfd("PHỤ ĐỀ: abc")))
        assertEquals("Đi thôi", cleanText(nfd("JOHN: Đi thôi")))
    }

    @Test fun clean_cues_reindexes() {
        val cues = listOf(Cue(0, 1.0, 2.0, "♪"), Cue(1, 3.0, 4.0, "Chào"), Cue(2, 5.0, 6.0, "[x]"), Cue(3, 7.0, 8.5, "Tạm biệt"))
        assertEquals(listOf(Cue(0, 3.0, 4.0, "Chào"), Cue(1, 7.0, 8.5, "Tạm biệt")), cleanCues(cues))
    }
}
