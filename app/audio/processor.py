"""
Audio Processor for VYROX Voice Studio.
Handles loudness normalization, pause insertion, trimming, concatenation, and broadcast EQ.
"""
import numpy as np
from scipy import signal
from typing import List


def _peaking_eq_sos(center_hz: float, gain_db: float, q: float, sample_rate: int) -> np.ndarray:
    """Computes second-order section (SOS) coefficients for a peaking EQ biquad."""
    a_amp = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * center_hz / sample_rate
    alpha = np.sin(w0) / (2.0 * q)
    cos_w0 = np.cos(w0)

    b0 = 1.0 + alpha * a_amp
    b1 = -2.0 * cos_w0
    b2 = 1.0 - alpha * a_amp
    a0 = 1.0 + alpha / a_amp
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha / a_amp

    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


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
    def create_breath_pause(
        duration_sec: float,
        sample_rate: int = 24000,
        seed: int = 42,
    ) -> np.ndarray:
        """
        Generates a natural pause segment. For pauses >= 0.45s ([pause], paragraph break,
        [pause long]), embeds a subtle, warm band-limited (~450-2200 Hz, -38 dB) soft inhale
        right before the next sentence; shorter pauses remain pure silence.
        """
        total_samples = int(duration_sec * sample_rate)
        if total_samples <= 0:
            return np.zeros(0, dtype=np.float32)

        buf = np.zeros(total_samples, dtype=np.float32)
        if duration_sec < 0.45:
            return buf

        breath_len = min(int(0.18 * sample_rate), int(total_samples * 0.5))
        tail_gap = min(int(0.045 * sample_rate), total_samples - breath_len)
        start_idx = max(0, total_samples - breath_len - tail_gap)
        if breath_len < 64:
            return buf

        rng = np.random.default_rng(seed)
        noise = rng.standard_normal(breath_len).astype(np.float64)

        # Shape into warm vocal-tract inhale (450-2200 Hz) with zero harsh hiss
        bp_sos = signal.butter(2, [450.0, 2200.0], btype="bandpass", fs=sample_rate, output="sos")
        shaped = signal.sosfilt(bp_sos, noise)

        # Smooth asymmetric rise/decay envelope
        rise_len = int(breath_len * 0.6)
        fall_len = breath_len - rise_len
        rise = np.sin(np.linspace(0.0, np.pi / 2.0, rise_len)) ** 2
        fall = np.cos(np.linspace(0.0, np.pi / 2.0, fall_len)) ** 2
        env = np.concatenate([rise, fall])
        shaped *= env

        peak = float(np.max(np.abs(shaped)))
        if peak > 0:
            # Subtle ~ -38 dB inhale amplitude
            shaped = (shaped / peak) * 0.0125

        buf[start_idx:start_idx + breath_len] = shaped.astype(np.float32)
        return buf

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

    @staticmethod
    def apply_studio_eq(audio: np.ndarray, sample_rate: int = 24000) -> np.ndarray:
        """
        Applies broadcast voice EQ & soft-knee peak limiting (100% offline via SciPy):
        - 80 Hz high-pass filter to remove sub-bass rumble
        - +2.0 dB warmth boost around 190 Hz for chest presence
        - -1.5 dB de-harsh dip around 3.5 kHz to tame synthetic sibilance
        - Soft-knee peak limiting to -1.0 dBTP (0.891)
        """
        if len(audio) < 64:
            return audio

        x = audio.astype(np.float64, copy=True)

        # 1. 80 Hz high-pass filter
        hp_sos = signal.butter(2, 80.0, btype="highpass", fs=sample_rate, output="sos")
        x = signal.sosfilt(hp_sos, x)

        # 2. +2.0 dB chest warmth @ 190 Hz
        warm_sos = _peaking_eq_sos(190.0, gain_db=2.0, q=0.9, sample_rate=sample_rate)
        x = signal.sosfilt(warm_sos, x)

        # 3. -1.5 dB sibilance dip @ 3500 Hz
        deharsh_sos = _peaking_eq_sos(3500.0, gain_db=-1.5, q=1.4, sample_rate=sample_rate)
        x = signal.sosfilt(deharsh_sos, x)

        # 4. Gentle level normalization & soft-knee peak limiting to -1.0 dBTP
        ceiling = 10.0 ** (-1.0 / 20.0)  # ~0.89125
        peak = np.max(np.abs(x))
        if peak > 0:
            if peak > ceiling:
                x = ceiling * np.tanh(x / ceiling)
            elif peak < 0.70:
                x = x * (ceiling / peak) * 0.92

        return np.clip(x, -ceiling, ceiling).astype(np.float32)
