"""
Automated tests for OpenVoice V2 Voice Cloning, VoiceManager persistence,
and TTSEngine custom voice routing.
"""
import os
import tempfile
import numpy as np
import soundfile as sf

from app.tts.voice_cloner import VoiceCloner
from app.tts.voice_manager import VoiceManager
from app.tts.model_manager import ModelManager
from app.tts.engine import TTSEngine


def test_voice_cloner_create_persist_synthesize_and_delete():
    with tempfile.TemporaryDirectory() as tmpdir:
        sample_wav = os.path.join(tmpdir, "calib_sample.wav")
        custom_dir = os.path.join(tmpdir, "custom_voices")

        # Create 4 seconds of voiced-like synthetic audio with 0.5s leading/trailing silence
        sr = 24000
        t = np.linspace(0, 4.0, sr * 4, endpoint=False, dtype=np.float32)
        tone = (0.3 * np.sin(2 * np.pi * 140 * t) + 0.15 * np.sin(2 * np.pi * 280 * t)).astype(np.float32)
        silence = np.zeros(int(sr * 0.5), dtype=np.float32)
        full_sig = np.concatenate([silence, tone, silence])
        sf.write(sample_wav, full_sig, sr)

        cloner = VoiceCloner(models_dir="models", custom_voices_dir=custom_dir)
        assert cloner.is_converter_ready()

        meta = cloner.create_cloned_voice(
            character_name="abhi_studio",
            audio_path=sample_wav,
            language_code="en",
            gender="Male",
        )
        assert meta["id"] == "custom_abhi_studio"
        assert os.path.exists(meta["se_path"])
        assert os.path.exists(os.path.join(custom_dir, "custom_abhi_studio.json"))

        # Verify VoiceManager discovers the persisted custom voice
        vm = VoiceManager("voices", custom_voices_dir=custom_dir)
        en_voices = vm.list_voices(filter_language="en")
        ids = [v["id"] for v in en_voices]
        assert "custom_abhi_studio" in ids
        info = vm.get_voice_info("custom_abhi_studio")
        assert info["is_custom"] is True

        # Verify TTSEngine routes custom_abhi_studio through Kokoro + OpenVoice V2 + Studio EQ
        mm = ModelManager("models")
        engine = TTSEngine(mm, vm)
        res = engine.generate_script(
            script="Welcome to Codvexa Vyrox! [pause short] Let's test OpenVoice V2.",
            voice="custom_abhi_studio",
            speed=1.0,
            temp_dir=os.path.join(tmpdir, "temp"),
        )
        assert res["status"] == "completed"
        assert res["sample_rate"] == 24000
        assert len(res["audio"]) > 0
        assert res["audio"].dtype == np.float32

        # Verify deletion
        assert cloner.delete_custom_voice("custom_abhi_studio") is True
        vm_after = VoiceManager("voices", custom_voices_dir=custom_dir)
        assert "custom_abhi_studio" not in [v["id"] for v in vm_after.list_voices()]
