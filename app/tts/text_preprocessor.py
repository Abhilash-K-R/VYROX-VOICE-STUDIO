"""
Text Preprocessor for VYROX Voice Studio.
Performs clean sentence-aware text normalization, YouTube script formatting,
character and word counting, and script validation for English and Kannada (ಕನ್ನಡ).
"""
import re
from typing import Tuple, List
from app.core.exceptions import ScriptValidationError

class TextPreprocessor:
    """Preprocesses raw YouTube video scripts for optimal TTS synthesis."""

    # Common English abbreviations to prevent accidental sentence splitting
    ABBREVIATIONS = (
        r"\b(e\.g\.|i\.e\.|mr\.|mrs\.|ms\.|dr\.|prof\.|vs\.|etc\.|inc\.|ltd\.|co\.|corp\.|dept\.|approx\.)"
    )

    # Kannada Unicode block: \u0C80 to \u0CFF
    KANNADA_REGEX = re.compile(r"[\u0C80-\u0CFF]")

    @classmethod
    def detect_language(cls, text: str) -> str:
        """
        Detects whether text is primarily Kannada or English.
        Returns 'kn' if Kannada characters are present, else 'en'.
        """
        if not text:
            return "en"
        kannada_chars = len(cls.KANNADA_REGEX.findall(text))
        return "kn" if kannada_chars > 0 else "en"

    @classmethod
    def is_kannada_text(cls, text: str) -> bool:
        """Returns True if text contains Kannada script characters."""
        return cls.detect_language(text) == "kn"

    @classmethod
    def clean_text(cls, text: str) -> str:
        """Cleans and normalizes script text while preserving punctuation and meaning."""
        if not text:
            return ""
            
        # Normalize newlines
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        
        # Replace smart quotes and dashes with standard equivalents
        replacements = {
            "“": '"', "”": '"', "‘": "'", "’": "'",
            "—": " - ", "–": " - ", "…": "...",
            "\u200b": "", "\ufeff": "", "\xa0": " "
        }
        for orig, repl in replacements.items():
            text = text.replace(orig, repl)
            
        # Replace multiple spaces with single space within lines
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
        # Remove excessive empty lines (keep at most 2 for paragraph breaks)
        cleaned_text = "\n".join(lines)
        cleaned_text = re.sub(r"\n{3,}", "\n\n", cleaned_text)
        return cleaned_text.strip()

    @classmethod
    def validate_script(cls, script: str) -> Tuple[bool, str]:
        """Validates that a script has sufficient content for speech generation."""
        if not script or not script.strip():
            return False, "The script is empty. Please enter or paste your YouTube script."
            
        cleaned = cls.clean_text(script)
        words = cls.get_word_count(cleaned)
        if words == 0:
            return False, "The script contains no pronounceable words."
            
        return True, ""

    @classmethod
    def get_word_count(cls, text: str) -> int:
        """Returns the word count of the text (supports both English and Kannada words)."""
        if not text:
            return 0
        words = re.findall(r"[\u0C80-\u0CFFa-zA-Z0-9]+", text)
        return len(words)

    @classmethod
    def get_char_count(cls, text: str) -> int:
        """Returns character count (excluding trailing whitespace)."""
        return len(text.strip()) if text else 0

    @classmethod
    def estimate_duration_seconds(cls, text: str, speed: float = 1.0, is_kannada: Optional[bool] = None) -> float:
        """
        Estimates speech duration based on average speaking rate.
        English: ~150 words per minute.
        Kannada: ~135 words per minute.
        """
        words = cls.get_word_count(text)
        if words == 0:
            return 0.0
            
        if is_kannada is not None:
            lang = "kn" if is_kannada else "en"
        else:
            lang = cls.detect_language(text)
        base_wpm = 135.0 if lang == "kn" else 150.0
        words_per_minute = base_wpm * max(0.5, min(2.0, speed))
        return (words / words_per_minute) * 60.0
