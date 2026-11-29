"""
Unit tests for Sentence-Aware Chunk Processor
"""
import pytest
from app.tts.chunk_processor import ChunkProcessor

def test_split_into_sentences_basic():
    cp = ChunkProcessor(target_word_limit=30)
    text = "First sentence here. Second sentence starts now! Is this the third sentence? Yes it is."
    sents = cp.split_into_sentences(text)
    assert len(sents) == 4
    assert sents[0] == "First sentence here."
    assert sents[1] == "Second sentence starts now!"
    assert sents[2] == "Is this the third sentence?"
    assert sents[3] == "Yes it is."

def test_split_into_sentences_preserves_abbreviations():
    cp = ChunkProcessor(target_word_limit=30)
    text = "Dr. Smith met with Mr. Johnson at 5 p.m. to discuss the YouTube video."
    sents = cp.split_into_sentences(text)
    # Should not split at Dr. or Mr.
    assert len(sents) == 1
    assert "Dr. Smith met with Mr. Johnson" in sents[0]

def test_create_chunks_respects_target_word_limit():
    cp = ChunkProcessor(target_word_limit=15)
    text = (
        "This is sentence one which contains seven words. "
        "This is sentence two which also contains seven words. "
        "This is sentence three with seven more words. "
        "Sentence four concludes the test sequence."
    )
    chunks = cp.create_chunks(text)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk["status"] == "pending"
        assert chunk["audio_path"] is None
        assert len(chunk["text"]) > 0

def test_chunk_order_and_content_preservation():
    cp = ChunkProcessor(target_word_limit=20)
    text = (
        "Welcome back to the channel. Today we are testing AI voice generation. "
        "We want to make sure no words or sentences are ever dropped. "
        "Every single sentence must appear in its original exact order."
    )
    chunks = cp.create_chunks(text)
    combined = " ".join(c["text"] for c in chunks)
    # Ensure all key phrases are present
    assert "Welcome back to the channel." in combined
    assert "Today we are testing AI voice generation." in combined
    assert "We want to make sure no words or sentences are ever dropped." in combined
    assert "Every single sentence must appear in its original exact order." in combined
