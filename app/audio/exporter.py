"""
Audio Exporter for VYROX Voice Studio.
Exports generated speech to lossless WAV and compressed MP3 formats with metadata.
"""
import os
import shutil
import subprocess
import soundfile as sf
import numpy as np
from typing import Optional, Dict, Any
from app.core.exceptions import ExportError

class AudioExporter:
    """Handles audio file persistence and conversion to WAV and MP3."""

    @staticmethod
    def export_wav(audio_data: np.ndarray, dest_path: str, sample_rate: int = 24000) -> str:
        """Exports audio data to standard 16-bit PCM WAV."""
        dest_dir = os.path.dirname(dest_path)
        if dest_dir:
            os.makedirs(dest_dir, exist_ok=True)
            
        try:
            sf.write(dest_path, audio_data, sample_rate, subtype="PCM_16", format="WAV")
            return dest_path
        except Exception as e:
            raise ExportError(f"Failed to export WAV audio to {dest_path}: {e}")

    @staticmethod
    def export_mp3(audio_data: np.ndarray, dest_path: str, sample_rate: int = 24000, bitrate_kbps: int = 320) -> str:
        """
        Exports audio data to MP3. Uses soundfile native MP3 encoder.
        If native fails and ffmpeg is installed, falls back to ffmpeg.
        """
        dest_dir = os.path.dirname(dest_path)
        if dest_dir:
            os.makedirs(dest_dir, exist_ok=True)

        # 1. Try native SoundFile MP3 export
        try:
            sf.write(dest_path, audio_data, sample_rate, format="MP3")
            if os.path.exists(dest_path) and os.path.getsize(dest_path) > 100:
                return dest_path
        except Exception as native_err:
            print(f"[AudioExporter] Soundfile MP3 export failed, attempting FFmpeg fallback: {native_err}")

        # 2. FFmpeg Fallback if available
        ffmpeg_bin = shutil.which("ffmpeg")
        if ffmpeg_bin:
            wav_temp = dest_path + ".temp.wav"
            try:
                sf.write(wav_temp, audio_data, sample_rate, subtype="PCM_16", format="WAV")
                cmd = [
                    ffmpeg_bin, "-y", "-i", wav_temp,
                    "-codec:a", "libmp3lame",
                    "-b:a", f"{bitrate_kbps}k",
                    dest_path
                ]
                subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                return dest_path
            except Exception as ffmpeg_err:
                raise ExportError(f"Failed to export MP3 via FFmpeg: {ffmpeg_err}")
            finally:
                if os.path.exists(wav_temp):
                    try:
                        os.remove(wav_temp)
                    except Exception:
                        pass

        # If soundfile export succeeded, we already returned. If it reached here:
        raise ExportError(f"Unable to export to MP3. Neither native MP3 encoder nor FFmpeg succeeded.")

    @staticmethod
    def export_audio(
        audio_data: np.ndarray,
        dest_path: str,
        export_format: str = "mp3",
        sample_rate: int = 24000,
        keep_wav: bool = True
    ) -> Dict[str, str]:
        """
        Exports audio to requested format. If format is MP3 and keep_wav is True,
        also exports a sibling .wav file so high-fidelity master is retained.
        """
        results = {}
        base_no_ext, _ = os.path.splitext(dest_path)
        
        fmt = export_format.lower().strip()
        if fmt == "wav":
            wav_path = base_no_ext + ".wav"
            AudioExporter.export_wav(audio_data, wav_path, sample_rate)
            results["wav"] = wav_path
            results["primary"] = wav_path
        else:
            # MP3
            mp3_path = base_no_ext + ".mp3"
            AudioExporter.export_mp3(audio_data, mp3_path, sample_rate)
            results["mp3"] = mp3_path
            results["primary"] = mp3_path
            
            if keep_wav:
                wav_path = base_no_ext + ".wav"
                AudioExporter.export_wav(audio_data, wav_path, sample_rate)
                results["wav"] = wav_path
                
        return results
