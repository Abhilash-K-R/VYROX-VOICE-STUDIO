"""
Unit tests for Text Preprocessor
"""
import pytest
from app.tts.text_preprocessor import TextPreprocessor

def test_clean_text_normalizes_whitespace():
    raw = "Hello   world!  \r\n\r\nThis is a   test. \n\n\n\nAnother line."
    cleaned = TextPreprocessor.clean_text(raw)
    assert "Hello world!" in cleaned
    assert "\r" not in cleaned
    assert "\n\n\n" not in cleaned

def test_clean_text_replaces_smart_quotes_and_dashes():
    raw = "“Smart quotes” and ‘single quotes’ with em—dash and en–dash… ellipsis."
    cleaned = TextPreprocessor.clean_text(raw)
    assert '"Smart quotes"' in cleaned
    assert "'single quotes'" in cleaned
    assert " - " in cleaned
    assert "..." in cleaned

def test_validate_script_empty():
    valid, msg = TextPreprocessor.validate_script("")
    assert not valid
    assert "empty" in msg.lower()

    valid, msg = TextPreprocessor.validate_script("   \n\n\t  ")
    assert not valid

def test_validate_script_valid():
    valid, msg = TextPreprocessor.validate_script("This is a valid YouTube script introduction.")
    assert valid
    assert msg == ""

def test_word_and_char_counts():
    text = "The quick brown fox jumps over the lazy dog."
    assert TextPreprocessor.get_word_count(text) == 9
    assert TextPreprocessor.get_char_count(text) == len(text)

def test_duration_estimation():
    # 300 words at 150 wpm should take ~120 seconds (2 minutes)
    words_300 = "word " * 300
    est = TextPreprocessor.estimate_duration_seconds(words_300, speed=1.0)
    assert pytest.approx(est, rel=0.05) == 120.0

    # At 2.0x speed it should take ~60 seconds
    est_fast = TextPreprocessor.estimate_duration_seconds(words_300, speed=2.0)
    assert pytest.approx(est_fast, rel=0.05) == 60.0
