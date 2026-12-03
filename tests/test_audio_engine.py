"""
Unit tests for Audio Processor, WAV & MP3 Exporters, and Audio Player Controller
"""
import os
import tempfile
import numpy as np
import soundfile as sf
import pytest
from app.audio.processor import AudioProcessor
from app.audio.exporter import AudioExporter
from app.audio.player import AudioPlayer
from PySide6.QtWidgets import QApplication

@pytest.fixture(scope="session")
def qapp():
    import sys
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication.instance() or QApplication(sys.argv)
    return app

def test_audio_processor_normalize_peak():
    # Audio with peak 0.5
    audio = np.array([-0.5, 0.0, 0.25, 0.5], dtype=np.float32)
    normalized = AudioProcessor.normalize_peak(audio, target_peak=0.95)
    assert np.max(np.abs(normalized)) == pytest.approx(0.95)

def test_audio_processor_silence():
    silence = AudioProcessor.create_silence(0.5, sample_rate=24000)
    assert len(silence) == 12000
    assert np.all(silence == 0.0)

def test_audio_processor_concatenation():
    seg1 = np.ones(2400, dtype=np.float32)
    seg2 = np.ones(2400, dtype=np.float32)
    concat = AudioProcessor.concatenate_segments([seg1, seg2], pause_duration=0.1, sample_rate=24000)
    # seg1 (2400) + pause (2400) + seg2 (2400) = 7200
    assert len(concat) == 7200

def test_wav_export():
    temp_dir = tempfile.mkdtemp()
    dest = os.path.join(temp_dir, "test_output.wav")
    samples = np.sin(2 * np.pi * 440 * np.linspace(0, 1, 24000)).astype(np.float32)
    
    AudioExporter.export_wav(samples, dest, sample_rate=24000)
    assert os.path.exists(dest)
    info = sf.info(dest)
    assert info.samplerate == 24000
    assert info.frames == 24000
    assert info.format == "WAV"
    
    # Cleanup
    import shutil
    shutil.rmtree(temp_dir)

def test_mp3_export():
    temp_dir = tempfile.mkdtemp()
    dest = os.path.join(temp_dir, "test_output.mp3")
    samples = np.sin(2 * np.pi * 440 * np.linspace(0, 1, 24000)).astype(np.float32)
    
    AudioExporter.export_mp3(samples, dest, sample_rate=24000)
    assert os.path.exists(dest)
    assert os.path.getsize(dest) > 100
    
    # Cleanup
    import shutil
    shutil.rmtree(temp_dir)

def test_audio_player_controls(qapp):
    temp_dir = tempfile.mkdtemp()
    test_wav = os.path.join(temp_dir, "player_test.wav")
    samples = np.sin(2 * np.pi * 440 * np.linspace(0, 1, 24000)).astype(np.float32)
    sf.write(test_wav, samples, 24000)

    player = AudioPlayer()
    player.set_volume(0.5)
    assert player.get_volume() == pytest.approx(0.5, abs=0.05)

    player.load_audio(test_wav)
    assert player.current_file == test_wav

    # Test playback control calls
    player.play()
    player.pause()
    player.stop()

    import shutil
    shutil.rmtree(temp_dir)


def test_audio_processor_breath_pause():
    # Short pause (< 0.45s) remains pure silence
    short_p = AudioProcessor.create_breath_pause(0.25, sample_rate=24000)
    assert len(short_p) == 6000
    assert np.max(np.abs(short_p)) == 0.0

    # Medium/long pause (>= 0.45s) contains subtle soft inhale before next sentence
    med_p = AudioProcessor.create_breath_pause(0.50, sample_rate=24000, seed=7)
    assert len(med_p) == 12000
    assert med_p.dtype == np.float32
    peak = float(np.max(np.abs(med_p)))
    assert 0.002 < peak < 0.03
    # Leading and trailing edges are quiet
    assert np.max(np.abs(med_p[:1000])) == 0.0
    assert np.max(np.abs(med_p[-500:])) == 0.0
