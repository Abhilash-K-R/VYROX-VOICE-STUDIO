"""
Chunk Processor for VYROX Voice Studio.
Splits long YouTube scripts into natural, sentence-aware speech chunks.
Supports retry, caching, and state tracking for multi-thousand word scripts.
"""
import re
import os
import uuid
from typing import List, Dict, Any, Tuple
from app.tts.text_preprocessor import TextPreprocessor

class ChunkProcessor:
    """Intelligently chunks long text into sentence-aware segments."""

    def __init__(self, target_word_limit: int = 40):
        self.target_word_limit = target_word_limit

    def split_into_sentences(self, text: str) -> List[str]:
        """Splits text into sentences, respecting abbreviations and punctuation."""
        cleaned = TextPreprocessor.clean_text(text)
        if not cleaned:
            return []

        # Split on paragraph breaks first to respect script structural pauses
        paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
        all_sentences = []

        for p in paragraphs:
            # Regex splits on ., !, ?, । (danda), ॥ (double danda) followed by space or end of string
            raw_sents = re.split(r'(?<=[.!?।॥])\s+', p)
            current_sent = ""
            for s in raw_sents:
                s = s.strip()
                if not s:
                    continue
                if current_sent:
                    # Check if current_sent ends with abbreviation
                    if re.search(r'\b[A-Za-z]{1,3}\.$', current_sent):
                        current_sent += " " + s
                    else:
                        all_sentences.append(current_sent)
                        current_sent = s
                else:
                    current_sent = s
            if current_sent:
                all_sentences.append(current_sent)

        return all_sentences

    def create_chunks(self, script: str) -> List[Dict[str, Any]]:
        """Groups sentences into chunks that do not exceed the target word limit."""
        sentences = self.split_into_sentences(script)
        if not sentences:
            return []

        chunks = []
        current_chunk_sentences = []
        current_chunk_words = 0

        for sentence in sentences:
            sentence_words = TextPreprocessor.get_word_count(sentence)
            
            # If a single sentence is longer than word limit, we let it be its own chunk
            if sentence_words >= self.target_word_limit:
                if current_chunk_sentences:
                    chunk_text = " ".join(current_chunk_sentences).strip()
                    chunks.append({
                        "index": len(chunks),
                        "text": chunk_text,
                        "word_count": current_chunk_words,
                        "status": "pending",
                        "audio_path": None,
                        "duration": 0.0
                    })
                    current_chunk_sentences = []
                    current_chunk_words = 0
                    
                chunks.append({
                    "index": len(chunks),
                    "text": sentence.strip(),
                    "word_count": sentence_words,
                    "status": "pending",
                    "audio_path": None,
                    "duration": 0.0
                })
                continue

            if current_chunk_words + sentence_words > self.target_word_limit:
                chunk_text = " ".join(current_chunk_sentences).strip()
                chunks.append({
                    "index": len(chunks),
                    "text": chunk_text,
                    "word_count": current_chunk_words,
                    "status": "pending",
                    "audio_path": None,
                    "duration": 0.0
                })
                current_chunk_sentences = [sentence]
                current_chunk_words = sentence_words
            else:
                current_chunk_sentences.append(sentence)
                current_chunk_words += sentence_words

        if current_chunk_sentences:
            chunk_text = " ".join(current_chunk_sentences).strip()
            chunks.append({
                "index": len(chunks),
                "text": chunk_text,
                "word_count": current_chunk_words,
                "status": "pending",
                "audio_path": None,
                "duration": 0.0
            })

        return chunks
