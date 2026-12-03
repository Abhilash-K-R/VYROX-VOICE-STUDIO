"""
Automated tests for OpenVoice V2 Voice Cloning, VoiceManager persistence,
pitch-aligned base synthesis, voiced F0 tracking, acronym safety, and TTSEngine routing.
"""
import os
import tempfile
import numpy as np
import soundfile as sf

from app.tts.voice_cloner import (
    VoiceCloner,
    estimate_median_f0,
    apply_rational_pitch_shift,
    synthesize_pitch_aligned_base,
)
from app.tts.voice_manager import VoiceManager
from app.tts.model_manager import ModelManager
from app.tts.engine import TTSEngine
from app.tts.script_formatter import ScriptFormatter


def test_api_acronym_word_boundary_and_case_safety():
    text = "The capital city has rapid growth, while our API and APIs handle api calls."
    formatted = ScriptFormatter.apply_phonetics(text)
    assert "capital" in formatted
    assert "rapid" in formatted
    assert "A P I" in formatted
    assert "A P Is" in formatted
    assert "api" in formatted  # lowercase 'api' untouched


def test_pitch_shift_math_synthetic_harmonic():
    sr = 24000
    f0_orig = 120.0
    r = 1.15
    t = np.linspace(0, 2.0, sr * 2, endpoint=False, dtype=np.float32)
    sig = (0.4 * np.sin(2 * np.pi * f0_orig * t) + 0.2 * np.sin(2 * np.pi * 2 * f0_orig * t)).astype(np.float32)

    shifted = apply_rational_pitch_shift(sig, r)
    f0_before = estimate_median_f0(sig, sr, gender="Male")
    f0_after = estimate_median_f0(shifted, sr, gender="Male")

    assert abs((f0_after / f0_before) - r) <= 0.02 * r
    expected_len = len(sig) / r
    assert abs(len(shifted) - expected_len) <= 0.03 * expected_len


def test_pitch_shift_direction_and_duration_real_kokoro_clip():
    mm = ModelManager("models")
    vm = VoiceManager("voices")
    engine = TTSEngine(mm, vm)
    kokoro = engine.load_model()

    text = "Welcome back to the studio where we verify pitch alignment cleanly."
    base_audio, sr = kokoro.create(text=text, voice="am_michael", speed=1.0, lang="en-us")
    base_f0 = estimate_median_f0(base_audio, sr, gender="Male")

    target_f0 = base_f0 * 1.12
    aligned_audio, aligned_sr, r = synthesize_pitch_aligned_base(
        kokoro=kokoro,
        text=text,
        base_voice_id="am_michael",
        user_speed=1.0,
        target_f0_hz=target_f0,
        base_f0_hz=base_f0,
    )
    assert aligned_sr == sr
    aligned_f0 = estimate_median_f0(aligned_audio, aligned_sr, gender="Male")

    # Pitch moved upward in the direction of r and duration stayed close to 1.0x clip
    assert aligned_f0 > base_f0
    assert abs((aligned_f0 / base_f0) - r) <= 0.08 * r
    assert abs(len(aligned_audio) - len(base_audio)) <= 0.08 * len(base_audio)


def test_voice_cloner_create_persist_synthesize_and_delete():
    with tempfile.TemporaryDirectory() as tmpdir:
        sample_wav = os.path.join(tmpdir, "calib_sample.wav")
        custom_dir = os.path.join(tmpdir, "custom_voices")

        # Create 4 seconds of voiced-like synthetic audio with 0.5s leading/trailing silence
        sr = 24000
        t = np.linspace(0, 4.0, sr * 4, endpoint=False, dtype=np.float32)
        tone = (0.3 * np.sin(2 * np.pi * 135 * t) + 0.15 * np.sin(2 * np.pi * 270 * t)).astype(np.float32)
        silence = np.zeros(int(sr * 0.5), dtype=np.float32)
        full_sig = np.concatenate([silence, tone, silence])
        sf.write(sample_wav, full_sig, sr)

        mm = ModelManager("models")
        vm_base = VoiceManager("voices", custom_voices_dir=custom_dir)
        engine = TTSEngine(mm, vm_base)
        kokoro = engine.load_model()

        cloner = VoiceCloner(models_dir="models", custom_voices_dir=custom_dir)
        assert cloner.is_converter_ready()

        meta = cloner.create_cloned_voice(
            character_name="abhi_studio",
            audio_path=sample_wav,
            language_code="en",
            gender="Male",
            kokoro=kokoro,
        )
        assert meta["id"] == "custom_abhi_studio"
        assert os.path.exists(meta["se_path"])
        assert os.path.exists(meta["src_se_path"])
        assert meta["base_voice_id"].startswith(("am_", "bm_"))
        assert meta["f0_tracker"] in ("librosa.pyin", "pyworld", "autocorrelation_guarded")
        assert 2.0 ** (-4.0 / 12.0) <= meta["pitch_ratio_r"] <= 2.0 ** (4.0 / 12.0)
        assert os.path.exists(os.path.join(custom_dir, "custom_abhi_studio.json"))
        cache_file = os.path.join(custom_dir, "base_f0_cache.json")
        assert os.path.exists(cache_file)
        import json
        with open(cache_file, "r", encoding="utf-8") as cf:
            cache_keys = list(json.load(cf).keys())
        assert any(k.startswith(f"{meta['f0_tracker']}|") for k in cache_keys)

        # Verify VoiceManager discovers the persisted custom voice
        vm = VoiceManager("voices", custom_voices_dir=custom_dir)
        en_voices = vm.list_voices(filter_language="en")
        ids = [v["id"] for v in en_voices]
        assert "custom_abhi_studio" in ids
        info = vm.get_voice_info("custom_abhi_studio")
        assert info["is_custom"] is True

        # Verify TTSEngine routes custom_abhi_studio through pitch-aligned Kokoro + OpenVoice V2 + Studio EQ
        engine2 = TTSEngine(mm, vm)
        res = engine2.generate_script(
            script="Welcome to Codvexa Vyrox! [pause short] Let's test OpenVoice V2.",
            voice="custom_abhi_studio",
            speed=1.0,
            temp_dir=os.path.join(tmpdir, "temp"),
        )
        assert res["status"] == "completed"
        assert res["sample_rate"] == 24000
        assert len(res["audio"]) > 0
        assert res["audio"].dtype == np.float32

        # Verify deletion cleans up json, se, and src_se
        assert cloner.delete_custom_voice("custom_abhi_studio") is True
        assert not os.path.exists(meta["src_se_path"])
        vm_after = VoiceManager("voices", custom_voices_dir=custom_dir)
        assert "custom_abhi_studio" not in [v["id"] for v in vm_after.list_voices()]
