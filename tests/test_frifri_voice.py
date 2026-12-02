"""
Unit & Integration Tests for 'frifri' Voice Persona, Script Formatter, and Chirp 3: HD Engine.
"""
import pytest
import numpy as np
from app.tts.script_formatter import ScriptFormatter
from app.tts.voice_manager import VoiceManager
from app.tts.model_manager import ModelManager
from app.tts.engine import TTSEngine

def test_script_formatter_contractions():
    raw = "It is true that you can not do this because they are not ready."
    formatted = ScriptFormatter.apply_spoken_contractions(raw)
    assert "It's" in formatted
    assert "can't" in formatted
    assert "aren't" in formatted

def test_script_formatter_markdown_stripping():
    raw = "# Title\n**Bold** text with `code` and [link](https://example.com) and *italic*.\n- Bullet 1\n- Bullet 2"
    stripped = ScriptFormatter.strip_markdown(raw)
    assert "#" not in stripped
    assert "*" not in stripped
    assert "`" not in stripped
    assert "http" not in stripped
    assert "Bold" in stripped
    assert "italic" in stripped

def test_script_formatter_pause_normalization():
    raw = "Hello [short pause] world [long pause] again [pause medium] end."
    normalized = ScriptFormatter.normalize_pause_tags(raw)
    assert "[pause short]" in normalized
    assert "[pause long]" in normalized
    assert "[pause]" in normalized

def test_script_formatter_offline_pause_conversion():
    raw = "Section one [pause short] section two [pause] section three [pause long] conclusion."
    offline = ScriptFormatter.convert_pause_tags_for_offline(raw)
    assert "[pause" not in offline
    assert "," in offline
    assert "." in offline
    assert "..." in offline

def test_script_formatter_byte_safe_chunking():
    # Long text with non-ascii characters
    long_text = "ಇದು ಕನ್ನಡ ಪರೀಕ್ಷಾ ವಾಕ್ಯ. " * 300
    chunks = ScriptFormatter.split_into_byte_safe_chunks(long_text, max_bytes=1000)
    assert len(chunks) > 1
    for c in chunks:
        assert len(c.encode("utf-8")) <= 1000

def test_frifri_voice_catalog_registration():
    vm = VoiceManager("voices")
    en_voices = vm.list_voices(filter_language="en")
    en_ids = [v["id"] for v in en_voices]
    assert "am_frifri" in en_ids
    
    frifri_info = vm.get_voice_info("am_frifri")
    assert frifri_info["name"] == "frifri"
    assert frifri_info["gender"] == "Male"
    assert "Conversational" in frifri_info["style"]

    kn_voices = vm.list_voices(filter_language="kn")
    kn_ids = [v["id"] for v in kn_voices]
    assert "kn_frifri" in kn_ids

def test_frifri_english_speech_generation():
    mm = ModelManager("models")
    vm = VoiceManager("voices")
    engine = TTSEngine(mm, vm)
    
    text = "Hey there! It is great to see you. [pause short] Grab a cup of coffee and relax."
    audio, sr = engine.generate_chunk(text, voice="am_frifri", speed=0.95)
    
    assert len(audio) > 0
    assert sr == 24000
    assert isinstance(audio, np.ndarray)
    assert audio.dtype == np.float32

def test_frifri_kannada_speech_generation():
    mm = ModelManager("models")
    vm = VoiceManager("voices")
    engine = TTSEngine(mm, vm)
    
    text = "ನಮಸ್ಕಾರ, ಇದು ಫ್ರಿಫ್ರಿ ಧ್ವನಿ."
    audio, sr = engine.generate_chunk(text, voice="kn_frifri", speed=1.0)
    
    assert len(audio) > 0
    assert sr == 24000
    assert isinstance(audio, np.ndarray)


def test_phonetic_dictionary_and_timestamps():
    raw = "Welcome to CODVEXA VYROX! At 10:00 AM IST we cover IDOR, OSINT, PCAP, Stego, CTFs, Burp Suite, TCS NQT, and HQX{abc_123} at 12:30 for hex a-f and 0-9."
    formatted = ScriptFormatter.format_script(raw, naturalize=True)

    assert "Cod-vexa Vie-rox" in formatted
    assert "10 A M" in formatted
    assert "I S T" in formatted
    assert "eye-door" in formatted
    assert "oh-sint" in formatted
    assert "P cap" in formatted
    assert "steg-oh" in formatted
    assert "C T Fs" in formatted
    assert "Burp Sweet" in formatted
    assert "T C S N Q T" in formatted
    assert "H Q X flag" in formatted
    assert "12 30" in formatted
    assert "A to F" in formatted
    assert "0 to 9" in formatted

    # Case-sensitive check: lowercase 'ist' must not become 'I S T'
    assert "I S T" not in ScriptFormatter.apply_phonetics("Das ist gut.")


def test_chunk_processor_pause_tags_and_paragraphs():
    from app.tts.chunk_processor import ChunkProcessor
    cp = ChunkProcessor(target_word_limit=40)
    script = (
        "Hook line [pause short] second beat [pause] third beat.\n\n"
        "New section [pause long] closing thought."
    )
    chunks = cp.create_chunks(script)
    assert len(chunks) == 5
    assert chunks[0]["pause_after_sec"] == 0.25
    assert chunks[1]["pause_after_sec"] == 0.50
    assert chunks[2]["pause_after_sec"] == 0.60
    assert chunks[3]["pause_after_sec"] == 0.85
    assert chunks[4]["pause_after_sec"] == 0.25
    for c in chunks:
        assert "[pause" not in c["text"]


def test_audio_processor_studio_eq():
    from app.audio.processor import AudioProcessor
    sr = 24000
    t = np.linspace(0, 0.5, int(sr * 0.5), endpoint=False, dtype=np.float32)
    # Loud synthetic signal with sub-bass and high-frequency content
    sig = (0.8 * np.sin(2 * np.pi * 40 * t) + 0.8 * np.sin(2 * np.pi * 190 * t) + 0.5 * np.sin(2 * np.pi * 3500 * t)).astype(np.float32)
    processed = AudioProcessor.apply_studio_eq(sig, sample_rate=sr)
    assert processed.dtype == np.float32
    assert len(processed) == len(sig)
    assert np.max(np.abs(processed)) <= 0.892
