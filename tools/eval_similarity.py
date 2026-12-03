"""
Dev-only evaluation script: compares a generated clone WAV against a held-out
real reference WAV using an independent speaker encoder (resemblyzer or
SpeechBrain ECAPA if installed) and reports median F0 & F0 std for both clips.
Excluded from dist/.
"""
import os
import sys
import argparse
import numpy as np
import soundfile as sf

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.tts.voice_cloner import estimate_median_f0


def _frame_f0_stats(audio: np.ndarray, sr: int, gender: str = "Male"):
    med = estimate_median_f0(audio, sr, gender=gender)
    # Also compute windowed F0 spread if librosa.pyin is present, else slice 1s windows
    vals = []
    step = sr
    for i in range(0, max(1, len(audio) - step + 1), step):
        seg = audio[i:i + step]
        if len(seg) >= int(sr * 0.3):
            vals.append(estimate_median_f0(seg, sr, gender=gender))
    std = float(np.std(vals)) if len(vals) > 1 else 0.0
    return med, std


def _independent_similarity(ref_path: str, gen_path: str):
    # 1. Try resemblyzer
    try:
        from resemblyzer import VoiceEncoder, preprocess_wav
        enc = VoiceEncoder("cpu")
        emb1 = enc.embed_utterance(preprocess_wav(ref_path))
        emb2 = enc.embed_utterance(preprocess_wav(gen_path))
        sim = float(np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2) + 1e-8))
        return "resemblyzer", sim
    except Exception:
        pass

    # 2. Try SpeechBrain ECAPA
    try:
        import torch
        from speechbrain.inference.speaker import EncoderClassifier
        classifier = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb")
        a1, _ = sf.read(ref_path, dtype="float32", always_2d=False)
        a2, _ = sf.read(gen_path, dtype="float32", always_2d=False)
        e1 = classifier.encode_batch(torch.from_numpy(a1).unsqueeze(0)).squeeze().numpy()
        e2 = classifier.encode_batch(torch.from_numpy(a2).unsqueeze(0)).squeeze().numpy()
        sim = float(np.dot(e1, e2) / (np.linalg.norm(e1) * np.linalg.norm(e2) + 1e-8))
        return "speechbrain-ecapa", sim
    except Exception:
        pass

    return None, None


def main():
    parser = argparse.ArgumentParser(description="Evaluate cloned WAV vs held-out reference WAV.")
    parser.add_argument("ref_wav", help="Path to held-out real reference WAV")
    parser.add_argument("gen_wav", help="Path to generated clone WAV")
    parser.add_argument("--gender", default="Male", choices=["Male", "Female"])
    args = parser.parse_args()

    ref_audio, ref_sr = sf.read(args.ref_wav, dtype="float32", always_2d=False)
    gen_audio, gen_sr = sf.read(args.gen_wav, dtype="float32", always_2d=False)
    if ref_audio.ndim > 1:
        ref_audio = np.mean(ref_audio, axis=1)
    if gen_audio.ndim > 1:
        gen_audio = np.mean(gen_audio, axis=1)

    ref_med, ref_std = _frame_f0_stats(ref_audio, ref_sr, args.gender)
    gen_med, gen_std = _frame_f0_stats(gen_audio, gen_sr, args.gender)

    print(f"Reference F0: median={ref_med:.2f} Hz, std={ref_std:.2f} Hz")
    print(f"Generated F0: median={gen_med:.2f} Hz, std={gen_std:.2f} Hz")

    backend, sim = _independent_similarity(args.ref_wav, args.gen_wav)
    if backend:
        print(f"Independent Speaker Similarity ({backend}): {sim:.4f}")
    else:
        print("[Notice] Neither `resemblyzer` nor `speechbrain` is installed in this dev env; skipping speaker similarity score.")


if __name__ == "__main__":
    main()
