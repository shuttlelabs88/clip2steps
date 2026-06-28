from app.text_utils import strip_vtt_or_srt, word_count


def test_word_count():
    assert word_count("This is a test.") == 4


def test_strip_vtt_or_srt():
    raw = """WEBVTT

00:00:01.000 --> 00:00:02.000
Hello <c>world</c>

00:00:02.000 --> 00:00:03.000
Hello <c>world</c>

00:00:03.000 --> 00:00:04.000
Next line
"""
    assert strip_vtt_or_srt(raw) == "Hello world Next line"
