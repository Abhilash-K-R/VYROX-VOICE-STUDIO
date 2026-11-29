"""
Audio Processor for VYROX Voice Studio.
Handles loudness normalization, pause insertion, trimming, and concatenation.
"""
import numpy as np
from typing import List

class AudioProcessor:
    """Provides audio signal transformations for speech generation."""

    @staticmethod
    def normalize_peak(audio: np.ndarray, target_peak: float = 0.95) -> np.ndarray:
        """Normalizes audio peak to avoid clipping while maximizing clear loudness."""
        if len(audio) == 0:
            return audio
        max_val = np.max(np.abs(audio))
        if max_val > 0:
            return audio * (target_peak / max_val)
        return audio

    @staticmethod
    def create_silence(duration_sec: float, sample_rate: int = 24000) -> np.ndarray:
        """Generates a silent audio segment of specified duration."""
        samples = int(duration_sec * sample_rate)
        return np.zeros(samples, dtype=np.float32)

    @staticmethod
    def concatenate_segments(segments: List[np.ndarray], pause_duration: float = 0.25, sample_rate: int = 24000) -> np.ndarray:
        """Concatenates multiple audio chunks with natural pauses between them."""
        if not segments:
            return np.zeros(0, dtype=np.float32)
            
        silence = AudioProcessor.create_silence(pause_duration, sample_rate)
        combined = []
        for i, seg in enumerate(segments):
            combined.append(seg)
            if i < len(segments) - 1 and len(silence) > 0:
                combined.append(silence)
                
        return np.concatenate(combined)

    @staticmethod
    def apply_fade(audio: np.ndarray, fade_in_ms: int = 15, fade_out_ms: int = 25, sample_rate: int = 24000) -> np.ndarray:
        """Applies subtle fade in and fade out to avoid clicks or pops."""
        if len(audio) == 0:
            return audio
            
        fade_in_len = int(fade_in_ms * sample_rate / 1000)
        fade_out_len = int(fade_out_ms * sample_rate / 1000)
        
        audio = audio.copy()
        if len(audio) >= fade_in_len + fade_out_len:
            fade_in_curve = np.linspace(0.0, 1.0, fade_in_len, dtype=np.float32)
            fade_out_curve = np.linspace(1.0, 0.0, fade_out_len, dtype=np.float32)
            audio[:fade_in_len] *= fade_in_curve
            audio[-fade_out_len:] *= fade_out_curve
            
        return audio
