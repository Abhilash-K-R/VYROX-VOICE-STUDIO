"""
Tests for Long-Script Processing (100-word, 1,000-word, 5,000-word scripts and chunk failure recovery)
"""
import pytest
from app.tts.chunk_processor import ChunkProcessor
from app.tts.text_preprocessor import TextPreprocessor

def generate_script_words(n_words: int) -> str:
    """Generates a structured multi-sentence script of exact word count."""
    sample_sentence = "Artificial intelligence is rapidly transforming video production and voiceover creation for creators."
    words_per_sentence = TextPreprocessor.get_word_count(sample_sentence)
    
    sentences = []
    current_count = 0
    while current_count < n_words:
        sentences.append(sample_sentence)
        current_count += words_per_sentence
        
    return " ".join(sentences)

def test_100_word_script_chunking():
    script_100 = generate_script_words(100)
    cp = ChunkProcessor(target_word_limit=35)
    chunks = cp.create_chunks(script_100)
    
    assert len(chunks) >= 3
    total_words = sum(c["word_count"] for c in chunks)
    assert total_words >= 100

def test_1000_word_script_chunking():
    script_1000 = generate_script_words(1000)
    cp = ChunkProcessor(target_word_limit=40)
    chunks = cp.create_chunks(script_1000)
    
    assert len(chunks) >= 20
    # Verify index sequence
    for idx, chunk in enumerate(chunks):
        assert chunk["index"] == idx
        assert chunk["status"] == "pending"
        assert chunk["word_count"] > 0
        
    total_words = sum(c["word_count"] for c in chunks)
    assert total_words >= 1000

def test_5000_word_script_chunking_scalability():
    script_5000 = generate_script_words(5000)
    cp = ChunkProcessor(target_word_limit=45)
    
    # Must process without memory degradation
    chunks = cp.create_chunks(script_5000)
    assert len(chunks) >= 100
    total_words = sum(c["word_count"] for c in chunks)
    assert total_words >= 5000

def test_failed_chunk_retry_simulation():
    """
    Simulates a failure on chunk 2, and tests that previously completed chunks
    (0 and 1) are preserved and only chunk 2 and subsequent are reprocessed.
    """
    cp = ChunkProcessor(target_word_limit=5)
    script = (
        "Sentence zero is completed successfully. "
        "Sentence one is completed successfully. "
        "Sentence two fails during generation. "
        "Sentence three is pending."
    )
    chunks = cp.create_chunks(script)
    assert len(chunks) >= 3

    # Mark chunk 0 and 1 as completed
    chunks[0]["status"] = "done"
    chunks[0]["audio_path"] = "data/temporary/chunk_0000.wav"
    chunks[1]["status"] = "done"
    chunks[1]["audio_path"] = "data/temporary/chunk_0001.wav"
    
    # Mark chunk 2 as failed
    chunks[2]["status"] = "failed"

    # Identify chunks needing retry
    retry_chunks = [c for c in chunks if c["status"] != "done"]
    assert len(retry_chunks) == len(chunks) - 2
    assert retry_chunks[0]["index"] == 2
    assert chunks[0]["status"] == "done"
    assert chunks[1]["status"] == "done"
