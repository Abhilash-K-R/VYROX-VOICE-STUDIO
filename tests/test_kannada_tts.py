"""
Automated Unit Tests for Kannada TTS Integration in VYROX Voice Studio.
Verifies offline Kannada synthesis, voice routing, chunking, and language detection.
"""
import os
import pytest
import numpy as np
from app.tts.text_preprocessor import TextPreprocessor
from app.tts.chunk_processor import ChunkProcessor
from app.tts.voice_manager import VoiceManager
from app.tts.kannada_engine import KannadaTTSEngine
from app.tts.engine import TTSEngine

def test_kannada_text_detection():
    english_text = "This is a natural English YouTube voiceover."
    kannada_text = "ಇದು ಕನ್ನಡ ಭಾಷೆಯ ಧ್ವನಿ."
    mixed_text = "Hello ಸ್ನೇಹಿತರೇ, welcome to YouTube!"

    assert TextPreprocessor.is_kannada_text(english_text) is False
    assert TextPreprocessor.is_kannada_text(kannada_text) is True
    assert TextPreprocessor.is_kannada_text(mixed_text) is True

def test_kannada_word_count_and_duration():
    kannada_text = "ನಮಸ್ಕಾರ ಸ್ನೇಹಿತರೇ, ಈ ವೀಡಿಯೊದಲ್ಲಿ ನಾವು ಕೃತಕ ಬುದ್ಧಿಮತ್ತೆಯ ಬಗ್ಗೆ ತಿಳಿಯೋಣ."
    word_count = TextPreprocessor.get_word_count(kannada_text)
    assert word_count > 5

    duration_1x = TextPreprocessor.estimate_duration_seconds(kannada_text, speed=1.0, is_kannada=True)
    duration_2x = TextPreprocessor.estimate_duration_seconds(kannada_text, speed=2.0, is_kannada=True)
    assert duration_1x > 0
    assert duration_2x < duration_1x

def test_kannada_chunk_processor():
    kannada_script = (
        "ಕೃತಕ ಬುದ್ಧಿಮತ್ತೆ ಇಂದು ಜಗತ್ತನ್ನು ಬದಲಾಯಿಸುತ್ತಿದೆ। "
        "ಇದು ಯೂಟ್ಯೂಬ್ ವೀಡಿಯೊಗಳಿಗೆ ಅತ್ಯುತ್ತಮ ಧ್ವನಿ ನೀಡುತ್ತದೆ॥ "
        "ನೀವು ಇದನ್ನು ಸುಲಭವಾಗಿ ಬಳಸಬಹುದು."
    )
    cp = ChunkProcessor(target_word_limit=10)
    chunks = cp.create_chunks(kannada_script)
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c["text"].strip()) > 0
        assert c["status"] == "pending"

def test_voice_manager_kannada_filtering():
    vm = VoiceManager("voices")
    all_voices = vm.list_voices()
    en_voices = vm.list_voices(filter_language="en")
    kn_voices = vm.list_voices(filter_language="kn")

    assert len(en_voices) > 0
    assert len(kn_voices) >= 2
    kn_ids = [v["id"] for v in kn_voices]
    assert "kn_deepa" in kn_ids
    assert "kn_ravi" in kn_ids
    assert "kn_frifri" in kn_ids

    # Verify voice info
    deepa_info = vm.get_voice_info("kn_deepa")
    assert deepa_info["gender"] == "Female"
    assert deepa_info["language"].lower() == "kannada" or deepa_info.get("language_code") == "kn"

def test_kannada_engine_offline_synthesis():
    kannada_model_dir = "models/kannada"
    if not os.path.exists(kannada_model_dir):
        pytest.skip("models/kannada directory not present")

    engine = KannadaTTSEngine(models_dir="models")
    assert engine.is_available() is True

    # Test short phrase synthesis
    audio, sr = engine.generate_speech("ನಮಸ್ಕಾರ ಗೆಳೆಯರೇ", voice="kn_deepa", speed=1.0)
    assert sr == 24000
    assert isinstance(audio, np.ndarray)
    assert audio.dtype == np.float32
    assert len(audio) > 0
    assert np.max(np.abs(audio)) <= 1.0

def test_tts_engine_kannada_routing():
    kannada_model_dir = "models/kannada"
    if not os.path.exists(kannada_model_dir):
        pytest.skip("models/kannada directory not present")

    from app.tts.model_manager import ModelManager
    engine = TTSEngine(model_manager=ModelManager("models"), voice_manager=VoiceManager("voices"))
    assert engine.kannada_engine is not None

    result = engine.generate_script(
        script="ಕನ್ನಡ ಧ್ವನಿ ಪರೀಕ್ಷೆ.",
        voice="kn_deepa",
        speed=1.0,
        language="kn"
    )

    assert result["status"] == "completed"
    assert result["sample_rate"] == 24000
    assert result["duration"] > 0
    assert len(result["audio"]) > 0
