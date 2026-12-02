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
    """Intelligently chunks long text into sentence-aware segments with pause durations."""

    PAUSE_TAG_DURATIONS = {
        "[pause short]": 0.25,
        "[pause]": 0.50,
        "[pause long]": 0.85,
    }
    DEFAULT_SENTENCE_PAUSE_SEC = 0.25
    PARAGRAPH_PAUSE_SEC = 0.60

    def __init__(self, target_word_limit: int = 40):
        self.target_word_limit = target_word_limit

    def _split_sentences_in_text(self, text: str) -> List[str]:
        """Splits a single block of text (without paragraph breaks) into sentences."""
        raw_sents = re.split(r'(?<=[.!?।॥])\s+', text)
        sentences = []
        current_sent = ""
        for s in raw_sents:
            s = s.strip()
            if not s:
                continue
            if current_sent:
                if re.search(r'\b[A-Za-z]{1,3}\.$', current_sent):
                    current_sent += " " + s
                else:
                    sentences.append(current_sent)
                    current_sent = s
            else:
                current_sent = s
        if current_sent:
            sentences.append(current_sent)
        return sentences

    def split_into_sentences(self, text: str) -> List[str]:
        """Splits text into sentences, respecting abbreviations and punctuation."""
        cleaned = TextPreprocessor.clean_text(text)
        if not cleaned:
            return []

        paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
        all_sentences = []
        for p in paragraphs:
            all_sentences.extend(self._split_sentences_in_text(p))
        return all_sentences

    def _split_by_pause_tags(self, paragraph: str) -> List[Tuple[str, float]]:
        """
        Splits a paragraph at [pause short], [pause], [pause long] tags,
        returning (segment_text, pause_after_sec) tuples.
        """
        pattern = r"(\[pause short\]|\[pause long\]|\[pause\])"
        parts = re.split(pattern, paragraph, flags=re.IGNORECASE)
        segments: List[Tuple[str, float]] = []
        current_text = ""

        for part in parts:
            lower = part.lower().strip()
            if lower in self.PAUSE_TAG_DURATIONS:
                if current_text.strip():
                    segments.append((current_text.strip(), self.PAUSE_TAG_DURATIONS[lower]))
                    current_text = ""
                elif segments:
                    # Consecutive or leading pause tag: extend previous pause if larger
                    prev_text, prev_pause = segments[-1]
                    segments[-1] = (prev_text, max(prev_pause, self.PAUSE_TAG_DURATIONS[lower]))
            else:
                current_text += part

        if current_text.strip():
            segments.append((current_text.strip(), self.DEFAULT_SENTENCE_PAUSE_SEC))

        return segments

    def create_chunks(self, script: str) -> List[Dict[str, Any]]:
        """
        Groups sentences into chunks that respect target_word_limit,
        explicit [pause ...] tags, and paragraph breaks (\n\n).
        """
        cleaned = TextPreprocessor.clean_text(script)
        if not cleaned:
            return []

        # Normalize pause tag variants before splitting
        from app.tts.script_formatter import ScriptFormatter
        cleaned = ScriptFormatter.normalize_pause_tags(cleaned)

        paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
        chunks: List[Dict[str, Any]] = []

        for p_idx, paragraph in enumerate(paragraphs):
            segments = self._split_by_pause_tags(paragraph)
            for seg_idx, (seg_text, seg_pause) in enumerate(segments):
                sentences = self._split_sentences_in_text(seg_text)
                if not sentences:
                    continue

                seg_chunks: List[Tuple[str, int]] = []
                curr_sents: List[str] = []
                curr_words = 0

                for sentence in sentences:
                    sentence_words = TextPreprocessor.get_word_count(sentence)
                    if sentence_words >= self.target_word_limit:
                        if curr_sents:
                            seg_chunks.append((" ".join(curr_sents).strip(), curr_words))
                            curr_sents = []
                            curr_words = 0
                        seg_chunks.append((sentence.strip(), sentence_words))
                        continue

                    if curr_words + sentence_words > self.target_word_limit:
                        seg_chunks.append((" ".join(curr_sents).strip(), curr_words))
                        curr_sents = [sentence]
                        curr_words = sentence_words
                    else:
                        curr_sents.append(sentence)
                        curr_words += sentence_words

                if curr_sents:
                    seg_chunks.append((" ".join(curr_sents).strip(), curr_words))

                for c_idx, (c_text, c_words) in enumerate(seg_chunks):
                    is_last_in_seg = (c_idx == len(seg_chunks) - 1)
                    is_last_in_para = is_last_in_seg and (seg_idx == len(segments) - 1)
                    pause_after = seg_pause if is_last_in_seg else self.DEFAULT_SENTENCE_PAUSE_SEC
                    if is_last_in_para and p_idx < len(paragraphs) - 1:
                        pause_after = max(pause_after, self.PARAGRAPH_PAUSE_SEC)

                    chunks.append({
                        "index": len(chunks),
                        "text": c_text,
                        "word_count": c_words,
                        "pause_after_sec": pause_after,
                        "status": "pending",
                        "audio_path": None,
                        "duration": 0.0,
                    })

        return chunks
