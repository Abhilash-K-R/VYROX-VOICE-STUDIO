"""
Integration tests for local TTS Speech Generation, Voices, Speed, Error Handling, and Offline Isolation
"""
import os
import socket
import pytest
import numpy as np
from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.engine import TTSEngine, CancellationToken
from app.core.exceptions import ModelNotFoundError, TTSError

@pytest.fixture(scope="module")
def tts_engine():
    mm = ModelManager("models")
    vm = VoiceManager("voices")
    return TTSEngine(mm, vm)

def test_models_discovery():
    mm = ModelManager("models")
    models = mm.list_available_models()
    assert len(models) >= 1
    # Check that either kokoro-v1.0.onnx or kokoro-v1.0.int8.onnx exists
    filenames = [m["filename"] for m in models]
    assert any("kokoro" in fn for fn in filenames)

def test_voices_discovery():
    vm = VoiceManager("voices")
    voices = vm.list_voices()
    assert len(voices) > 0
    voice_ids = [v["id"] for v in voices]
    assert "af_bella" in voice_ids
    assert "am_adam" in voice_ids
    assert "am_onyx" in voice_ids

def test_short_speech_generation(tts_engine):
    text = "Testing short speech synthesis with Kokoro."
    audio, sr = tts_engine.generate_chunk(text, voice="af_bella", speed=1.0)
    assert len(audio) > 0
    assert sr == 24000
    duration = len(audio) / sr
    assert 1.0 <= duration <= 6.0

def test_speech_speed_control(tts_engine):
    text = "Speed variation test for VYROX Voice Studio."
    audio_normal, sr = tts_engine.generate_chunk(text, voice="af_bella", speed=1.0)
    audio_fast, sr = tts_engine.generate_chunk(text, voice="af_bella", speed=1.5)
    
    # Fast audio should be strictly shorter in duration
    dur_normal = len(audio_normal) / sr
    dur_fast = len(audio_fast) / sr
    assert dur_fast < dur_normal

def test_script_generation_with_cancellation(tts_engine):
    script = (
        "This is paragraph one of our script. "
        "This is paragraph two of our script. "
        "This is paragraph three of our script."
    )
    token = CancellationToken()
    token.cancel()  # Pre-cancel to test immediate exit
    
    result = tts_engine.generate_script(
        script=script,
        voice="af_bella",
        speed=1.0,
        cancellation_token=token
    )
    assert result["status"] == "cancelled"

def test_missing_model_handling():
    mm = ModelManager("non_existent_models_dir")
    vm = VoiceManager("voices")
    engine = TTSEngine(mm, vm)
    with pytest.raises(ModelNotFoundError):
        engine.load_model("ghost_model.onnx")

def test_offline_isolation(tts_engine, monkeypatch):
    """
    Offline verification test:
    Blocks all network socket connections to ensure that speech generation
    runs 100% locally with zero internet dependency.
    """
    def block_network(*args, **kwargs):
        raise RuntimeError("Network access attempted! Application must operate 100% offline.")

    # Patch socket creation to disallow any outbound connection
    monkeypatch.setattr(socket, "socket", block_network)

    # Run generation with network blocked
    text = "VYROX Voice Studio operates completely offline without internet connectivity."
    audio, sr = tts_engine.generate_chunk(text, voice="af_bella", speed=1.0)
    assert len(audio) > 0
    assert sr == 24000
