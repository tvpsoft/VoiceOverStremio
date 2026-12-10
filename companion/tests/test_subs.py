from voiceover.subs.clean import clean_cues, clean_text
from voiceover.subs.parse import Cue, parse_subtitles

SRT_BYTES = (
    "﻿1\n00:00:48,950 --> 00:00:57,560\nPHIM: KÝ SINH TRÙNG 2019\nPHỤ ĐỀ: YuWeiSub\n\n"
    "2\n00:01:28,000 --> 00:01:29,740\nRồi, xong luôn\n"
).encode("utf-8")


def test_parse_srt_utf8():
    cues = parse_subtitles(SRT_BYTES, "movie.vi.srt")
    assert len(cues) == 2
    assert cues[0] == Cue(0, 48.95, 57.56, "PHIM: KÝ SINH TRÙNG 2019\nPHỤ ĐỀ: YuWeiSub")
    assert cues[1] == Cue(1, 88.0, 89.74, "Rồi, xong luôn")


def test_parse_cp1258_fallback():
    data = "1\n00:00:01,000 --> 00:00:02,500\nXin chào\n".encode("windows-1258")
    cues = parse_subtitles(data)
    assert cues == [Cue(0, 1.0, 2.5, "Xin chào")]


def test_parse_vtt_and_ass():
    vtt = "WEBVTT\n\n00:00:03.000 --> 00:00:04.500\nChào bạn\n".encode()
    assert parse_subtitles(vtt, "a.vtt") == [Cue(0, 3.0, 4.5, "Chào bạn")]
    ass = (
        "[Script Info]\nScriptType: v4.00+\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize\nStyle: Default,Arial,20\n\n[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:05.00,0:00:07.50,Default,,0,0,0,,Đi thôi\\Nnhanh lên\n"
    ).encode()
    assert parse_subtitles(ass, "a.ass") == [Cue(0, 5.0, 7.5, "Đi thôi\nnhanh lên")]


def test_parse_sorts_by_start():
    data = (
        "1\n00:00:10,000 --> 00:00:11,000\nSau\n\n2\n00:00:01,000 --> 00:00:02,000\nTrước\n"
    ).encode()
    assert [(c.index, c.text) for c in parse_subtitles(data)] == [(0, "Trước"), (1, "Sau")]


def test_strip_tags():
    assert clean_text("<i>Chạy đi!</i>") == "Chạy đi!"
    assert clean_text("{\\an8}Ở đây") == "Ở đây"


def test_drop_music_and_annotations():
    assert clean_text("♪ la la ♪") is None
    assert clean_text("[tiếng nhạc]") is None
    assert clean_text("(cười) Thật à?") == "Thật à?"


def test_strip_speaker_prefix():
    assert clean_text("JOHN: Đi thôi") == "Đi thôi"
    assert clean_text("- Anh à?\n- Gì?") == "Anh à? Gì?"
    assert clean_text("Lưu ý: cẩn thận") == "Lưu ý: cẩn thận"


def test_drops_credit_lines():
    assert clean_text("PHIM: KÝ SINH TRÙNG 2019\nPHỤ ĐỀ: YuWeiSub") is None
    assert clean_text("Dịch: abc") is None
    assert clean_text("Sub by XYZ") is None
    assert clean_text("  ...  ") is None


def test_clean_cues_reindexes():
    cues = [
        Cue(0, 1.0, 2.0, "PHỤ ĐỀ: abc"),
        Cue(1, 3.0, 4.0, "<i>Chào</i>"),
        Cue(2, 5.0, 6.0, "♪"),
        Cue(3, 7.0, 8.5, "Tạm biệt"),
    ]
    assert clean_cues(cues) == [Cue(0, 3.0, 4.0, "Chào"), Cue(1, 7.0, 8.5, "Tạm biệt")]


def test_nfd_input_normalized():
    import unicodedata

    nfd = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731
    assert clean_text(nfd("PHỤ ĐỀ: abc")) is None
    out = clean_text(nfd("JOHN: Đi thôi"))
    assert out == "Đi thôi"
    assert unicodedata.is_normalized("NFC", out)
    data = nfd("1\n00:00:01,000 --> 00:00:02,000\nXin chào\n").encode("utf-16")
    cue = parse_subtitles(data)[0]
    assert cue.text == "Xin chào" and unicodedata.is_normalized("NFC", cue.text)
    cp = nfd("1\n00:00:01,000 --> 00:00:02,000\nXin chào\n").encode("windows-1258")
    assert parse_subtitles(cp)[0].text == "Xin chào"


def test_dialogue_starting_with_phim_kept():
    assert clean_text("Phim - hay quá") == "Phim - hay quá"
    assert clean_text("Phim hay quá") == "Phim hay quá"
    assert clean_text("Phim: KÝ SINH TRÙNG") is None


def test_dash_prefixed_credit_dropped():
    assert clean_text("- Phụ đề: x") is None
    assert clean_text("- Anh à?\n- Dịch: abc") == "Anh à?"


def test_ted_translator_credits_are_dropped():
    from voiceover.subs.clean import clean_text
    assert clean_text("Translator: Hồng Khánh Lê\nReviewer: Thuc Huan Ha") is None
