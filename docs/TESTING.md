# TESTING & QUALITY ASSURANCE — VYROX VOICE STUDIO

## 1. Testing Strategy

VYROX Voice Studio includes an automated test suite implemented with **Pytest**.
The test suite validates:
- Text preprocessing, normalization, and metrics.
- Sentence-aware chunking and order preservation.
- Long script scalability (100-word, 1,000-word, and 5,000-word scripts).
- Chunk failure recovery and retry.
- Local ONNX model discovery and voice loading.
- CPU speech generation and speed modulation.
- 100% Offline network isolation (socket blocking).
- Audio signal processing, peak normalization, and concatenation.
- Native WAV and MP3 export.
- SQLite database persistence, WAL mode, and application restart recovery.

---

## 2. Test Execution & Results

To run the full test suite:
```powershell
python -m pytest -v
```

### Verified Test Results (30/30 Passed)

```text
tests/test_audio_engine.py::test_audio_processor_normalize_peak PASSED   [  3%]
tests/test_audio_engine.py::test_audio_processor_silence PASSED          [  6%]
tests/test_audio_engine.py::test_audio_processor_concatenation PASSED    [ 10%]
tests/test_audio_engine.py::test_wav_export PASSED                       [ 13%]
tests/test_audio_engine.py::test_mp3_export PASSED                       [ 16%]
tests/test_audio_engine.py::test_audio_player_controls PASSED            [ 20%]
tests/test_chunk_processor.py::test_split_into_sentences_basic PASSED    [ 23%]
tests/test_chunk_processor.py::test_split_into_sentences_preserves_abbreviations PASSED [ 26%]
tests/test_chunk_processor.py::test_create_chunks_respects_target_word_limit PASSED [ 30%]
tests/test_chunk_processor.py::test_chunk_order_and_content_preservation PASSED [ 33%]
tests/test_database.py::test_project_crud PASSED                         [ 36%]
tests/test_database.py::test_audio_record_and_history PASSED             [ 40%]
tests/test_database.py::test_application_restart_persistence PASSED      [ 43%]
tests/test_long_scripts.py::test_100_word_script_chunking PASSED         [ 46%]
tests/test_long_scripts.py::test_1000_word_script_chunking PASSED        [ 50%]
tests/test_long_scripts.py::test_5000_word_script_chunking_scalability PASSED [ 53%]
tests/test_long_scripts.py::test_failed_chunk_retry_simulation PASSED    [ 56%]
tests/test_text_preprocessor.py::test_clean_text_normalizes_whitespace PASSED [ 60%]
tests/test_text_preprocessor.py::test_clean_text_replaces_smart_quotes_and_dashes PASSED [ 63%]
tests/test_text_preprocessor.py::test_validate_script_empty PASSED       [ 66%]
tests/test_text_preprocessor.py::test_validate_script_valid PASSED       [ 70%]
tests/test_text_preprocessor.py::test_word_and_char_counts PASSED        [ 73%]
tests/test_text_preprocessor.py::test_duration_estimation PASSED         [ 76%]
tests/test_tts_generation.py::test_models_discovery PASSED               [ 80%]
tests/test_tts_generation.py::test_voices_discovery PASSED               [ 83%]
tests/test_tts_generation.py::test_short_speech_generation PASSED        [ 86%]
tests/test_tts_generation.py::test_speech_speed_control PASSED           [ 90%]
tests/test_tts_generation.py::test_script_generation_with_cancellation PASSED [ 93%]
tests/test_tts_generation.py::test_missing_model_handling PASSED         [ 96%]
tests/test_tts_generation.py::test_offline_isolation PASSED              [100%]

======================== 30 passed in 9.65s ========================
```

---

## 3. Offline Verification Test Detail

In `tests/test_tts_generation.py::test_offline_isolation`, standard socket creation (`socket.socket`) is intercepted and patched to raise an unhandled exception if any outbound network connection is attempted. The speech synthesis engine executes while network calls are blocked, proving zero external network dependencies.
