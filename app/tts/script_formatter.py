"""
Conversational Script Formatter & Pacer for VYROX Voice Studio.
Specially designed for 'frifri' (Natural Conversational Storyteller) and Chirp 3: HD.

Applies:
1. Spoken Contraction Naturalizer (stiff written words -> natural spoken contractions).
2. Markdown Stripper (cleans *, #, backticks, URLs, bullet points).
3. Pause Tag Handler ([pause short], [pause], [pause long]).
4. Byte-Safe UTF-8 Chunking (< 4,000 bytes at sentence boundaries).
"""
import re
from typing import List, Tuple

class ScriptFormatter:
    """Pre-TTS script cleaner, naturalizer, and byte-safe chunker."""

    # Common formal-to-spoken contraction mappings
    CONTRACTIONS = [
        (r"\b[Ii]t is\b", "it's"),
        (r"\b[Ii]t will\b", "it'll"),
        (r"\b[Dd]o not\b", "don't"),
        (r"\b[Dd]oes not\b", "doesn't"),
        (r"\b[Dd]id not\b", "didn't"),
        (r"\b[Cc]annot\b", "can't"),
        (r"\b[Cc]an not\b", "can't"),
        (r"\b[Cc]ould not\b", "couldn't"),
        (r"\b[Ww]ould not\b", "wouldn't"),
        (r"\b[Ss]hould not\b", "shouldn't"),
        (r"\b[Ii]s not\b", "isn't"),
        (r"\b[Aa]re not\b", "aren't"),
        (r"\b[Ww]as not\b", "wasn't"),
        (r"\b[Ww]ere not\b", "weren't"),
        (r"\b[Hh]ave not\b", "haven't"),
        (r"\b[Hh]as not\b", "hasn't"),
        (r"\b[Hh]ad not\b", "hadn't"),
        (r"\b[Yy]ou are\b", "you're"),
        (r"\b[Yy]ou will\b", "you'll"),
        (r"\b[Yy]ou have\b", "you've"),
        (r"\b[Yy]ou would\b", "you'd"),
        (r"\b[Tt]hey are\b", "they're"),
        (r"\b[Tt]hey will\b", "they'll"),
        (r"\b[Tt]hey have\b", "they've"),
        (r"\b[Ww]e are\b", "we're"),
        (r"\b[Ww]e will\b", "we'll"),
        (r"\b[Ww]e have\b", "we've"),
        (r"\b[Ii] am\b", "I'm"),
        (r"\b[Ii] will\b", "I'll"),
        (r"\b[Ii] have\b", "I've"),
        (r"\b[Tt]hat is\b", "that's"),
        (r"\b[Tt]here is\b", "there's"),
        (r"\b[Ww]hat is\b", "what's"),
    ]

    # Standard pause tags supported by Chirp 3: HD and local sample-accurate pausing
    PAUSE_SHORT = "[pause short]"
    PAUSE_MEDIUM = "[pause]"
    PAUSE_LONG = "[pause long]"

    # Phonetic pronunciation dictionary: (pattern, replacement, case_sensitive)
    # Ordered longest/most-specific first so multi-word phrases match before single tokens.
    PHONETIC_REPLACEMENTS = [
        # Channel & Branding
        (r"\bCODVEXA\s+VYROX\b", "Codvexa Vyrox", False),
        (r"\bCodvexa\b", "Cod-vexa", False),
        (r"\bVyrox\b", "Vie-rox", False),

        # Multi-word & special-syntax Cybersecurity / Placement terms
        (r"\bBurp\s+Suite\b", "Burp Sweet", False),
        (r"\bTCS\s+NQT\b", "T C S N Q T", True),
        (r"\bHQ(\d+)\{[^}]*\}", r"H Q \1 flag", False),
        (r"\bHQX\{[^}]*\}", "H Q X flag", False),

        # Cybersecurity & CTF Acronyms / Tools
        (r"\bCTFs\b", "C T Fs", True),
        (r"\bCTF\b", "C T F", True),
        (r"\bIST\b", "I S T", True),
        (r"\bIDOR\b", "eye-door", True),
        (r"\bOSINT\b", "oh-sint", True),
        (r"\bPCAP\b", "P cap", True),
        (r"\bStego\b", "steg-oh", False),
        (r"\bXSS\b", "X S S", True),
        (r"\bSQLi\b", "S Q L injection", False),
        (r"\bSSTI\b", "S S T I", True),
        (r"\bJWT\b", "J W T", True),
        (r"\bWireshark\b", "Wire-shark", False),
        (r"\bexiftool\b", "ex-if-tool", False),
        (r"\bbinwalk\b", "bin-walk", False),
        (r"\bnmap\b", "N-map", False),
        (r"\bcURL\b", "curl", False),
        (r"\bDevTools\b", "Dev Tools", False),

        # General Tech & Placement Terms
        (r"\bAPIs\b", "A P Is", True),
        (r"\bAPI\b", "A P I", True),
        (r"\bURLs\b", "U R Ls", True),
        (r"\bURL\b", "U R L", True),
        (r"\bCLI\b", "C L I", True),
        (r"\bGUI\b", "G U I", True),
        (r"\bJSON\b", "Jay-son", True),
        (r"\bYAML\b", "Yam-ul", True),
        (r"\bNoSQL\b", "No S Q L", False),
        (r"\bSQL\b", "S Q L", True),
        (r"\bOAuth\b", "Oh-auth", False),
        (r"\bregex\b", "reg-ex", False),
        (r"\basync\b", "ay-sink", False),
        (r"\bsudo\b", "soo-doo", False),
        (r"\bchmod\b", "change-mod", False),
        (r"\blocalhost\b", "local-host", False),
        (r"\bNextStep\b", "Next Step", False),
        (r"\bTCS\b", "T C S", True),
        (r"\bBPS\b", "B P S", True),
    ]

    @classmethod
    def strip_markdown(cls, text: str) -> str:
        """Removes markdown symbols, URLs, and code fences so speech flows cleanly."""
        if not text:
            return ""

        # Remove code blocks ```...```
        text = re.sub(r"```[\s\S]*?```", "", text)
        # Remove inline code `...`
        text = re.sub(r"`[^`]*`", "", text)
        # Remove URLs
        text = re.sub(r"https?://\S+", "", text)
        # Remove markdown headers (#, ##, etc.)
        text = re.sub(r"^\s*#{1,6}\s*", "", text, flags=re.MULTILINE)
        # Remove bold & italic (**text**, *text*, __text__, _text_)
        text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
        text = re.sub(r"\*([^*]+)\*", r"\1", text)
        text = re.sub(r"__([^_]+)__", r"\1", text)
        text = re.sub(r"_([^_]+)_", r"\1", text)
        # Remove blockquotes
        text = re.sub(r"^\s*>\s*", "", text, flags=re.MULTILINE)
        # Remove bullet points and lists (- , * , + , 1. )
        text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
        text = re.sub(r"^\s*\d+\.\s+", "", text, flags=re.MULTILINE)
        # Normalize whitespace while preserving paragraphs
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
        return "\n".join(lines).strip()

    @classmethod
    def apply_spoken_contractions(cls, text: str) -> str:
        """Transforms stiff written phrases into conversational spoken contractions."""
        if not text:
            return ""
        result = text
        for pattern, replacement in cls.CONTRACTIONS:
            # Preserve capitalization of first letter if at sentence start
            def replace_match(match):
                orig = match.group(0)
                if orig[0].isupper():
                    return replacement[0].upper() + replacement[1:]
                return replacement
            result = re.sub(pattern, replace_match, result)
        return result

    @classmethod
    def normalize_pause_tags(cls, text: str) -> str:
        """Normalizes various user pause shorthands into standard Chirp 3: HD tags."""
        if not text:
            return ""

        # Support explicit millisecond tags like [PAUSE_500ms] or [pause 850ms]
        def _ms_to_tag(match):
            ms = int(match.group(1))
            if ms <= 350:
                return cls.PAUSE_SHORT
            if ms <= 650:
                return cls.PAUSE_MEDIUM
            return cls.PAUSE_LONG

        text = re.sub(r"\[\s*pause[_\-\s]?(\d+)\s*ms\s*\]", _ms_to_tag, text, flags=re.IGNORECASE)
        # Short pause: [pause short], [pause-short], [short pause], [pause_short]
        text = re.sub(r"\[\s*(?:pause[_\-\s]?short|short[_\-\s]?pause)\s*\]", cls.PAUSE_SHORT, text, flags=re.IGNORECASE)
        # Long pause: [pause long], [pause-long], [long pause], [pause_long]
        text = re.sub(r"\[\s*(?:pause[_\-\s]?long|long[_\-\s]?pause)\s*\]", cls.PAUSE_LONG, text, flags=re.IGNORECASE)
        # Medium pause: [pause], [pause medium]
        text = re.sub(r"\[\s*(?:pause(?:\s*medium)?)\s*\]", cls.PAUSE_MEDIUM, text, flags=re.IGNORECASE)
        return text

    @classmethod
    def normalize_timestamps_and_ranges(cls, text: str) -> str:
        """
        Converts numeric timestamps and character ranges into natural spoken phrasing:
        - '10:00 AM' -> '10 A M', '4:30 PM' -> '4 30 P M'
        - '10:00' -> '10 o'clock', '12:30' -> '12 30'
        - 'a-f' / 'A-F' -> 'A to F', '0-9' -> '0 to 9'
        """
        if not text:
            return ""

        # 1. Timestamps with AM/PM (e.g., 10:00 AM, 4:30 pm)
        def _replace_ampm(match):
            hour = match.group(1)
            minute = match.group(2)
            meridiem = "A M" if match.group(3).upper() == "AM" else "P M"
            if minute == "00":
                return f"{hour} {meridiem}"
            return f"{hour} {minute} {meridiem}"

        text = re.sub(r"\b(\d{1,2}):(\d{2})\s*(AM|PM)\b", _replace_ampm, text, flags=re.IGNORECASE)

        # 2. Standalone 24h / clock timestamps (e.g., 10:00, 12:30, 3:45)
        def _replace_clock(match):
            hour = match.group(1)
            minute = match.group(2)
            if minute == "00":
                return f"{hour} o'clock"
            return f"{hour} {minute}"

        text = re.sub(r"\b(\d{1,2}):(\d{2})\b", _replace_clock, text)

        # 3. Character & digit ranges (a-f, A-F, 0-9)
        text = re.sub(r"\b([a-zA-Z])\s*-\s*([a-zA-Z])\b", lambda m: f"{m.group(1).upper()} to {m.group(2).upper()}" if m.group(1).lower() == "a" and m.group(2).lower() == "f" else m.group(0), text)
        text = re.sub(r"\b0\s*-\s*9\b", "0 to 9", text)
        return text

    @classmethod
    def apply_phonetics(cls, text: str) -> str:
        """Expands acronyms, tool names, and flag patterns into TTS-friendly phonetics."""
        if not text:
            return ""
        result = text
        for pattern, replacement, case_sensitive in cls.PHONETIC_REPLACEMENTS:
            flags = 0 if case_sensitive else re.IGNORECASE
            result = re.sub(pattern, replacement, result, flags=flags)
        return result

    @classmethod
    def format_script(cls, text: str, naturalize: bool = True) -> str:
        """
        Complete conversational formatting pipeline:
        1. Normalizes pause tags ([pause short], [pause], [pause long]).
        2. Strips markdown and technical artifacts.
        3. Normalizes timestamps and ranges.
        4. Applies phonetic dictionary for acronyms and brand/tech terms.
        5. Optionally converts formal phrasing to spoken contractions.
        """
        text = cls.normalize_pause_tags(text)
        text = cls.strip_markdown(text)
        text = cls.normalize_timestamps_and_ranges(text)
        text = cls.apply_phonetics(text)
        if naturalize:
            text = cls.apply_spoken_contractions(text)
        return text

    @classmethod
    def convert_pause_tags_for_offline(cls, text: str) -> str:
        """
        Translates Chirp 3: HD markup pause tags into punctuation-based acoustic pauses
        for local offline TTS engines (Kokoro / Indic-TTS):
        - [pause short] -> comma micro-pause (", ")
        - [pause]       -> period breath pause (". ")
        - [pause long]  -> section ellipsis break ("...\n\n")
        """
        text = text.replace(cls.PAUSE_SHORT, ", ")
        text = text.replace(cls.PAUSE_MEDIUM, ". ")
        text = text.replace(cls.PAUSE_LONG, "...\n\n")
        # Clean up any doubled punctuation
        text = re.sub(r",\s*,+", ",", text)
        text = re.sub(r"\.\s*\.+", "...", text)
        text = re.sub(r"[ \t]+", " ", text)
        return text.strip()

    @classmethod
    def split_into_byte_safe_chunks(cls, text: str, max_bytes: int = 3800) -> List[str]:
        """
        Splits text into chunks strictly under max_bytes in UTF-8 encoding.
        Splits preferentially at:
        1. Paragraph breaks (\n\n)
        2. Sentence boundaries (. ! ? or [pause long] / [pause])
        3. Comma / clause boundaries
        4. Word boundaries (fallback)
        """
        if not text or not text.strip():
            return []

        # If already fits in a single chunk, return immediately
        if len(text.encode("utf-8")) <= max_bytes:
            return [text.strip()]

        chunks = []
        # Split by paragraphs first
        paragraphs = text.split("\n\n")
        current_chunk = ""

        for p in paragraphs:
            p = p.strip()
            if not p:
                continue

            test_chunk = (current_chunk + "\n\n" + p).strip() if current_chunk else p
            if len(test_chunk.encode("utf-8")) <= max_bytes:
                current_chunk = test_chunk
            else:
                # Paragraph doesn't fit with current chunk
                if current_chunk:
                    chunks.append(current_chunk)
                    current_chunk = ""

                # If single paragraph itself is larger than max_bytes, split by sentences
                if len(p.encode("utf-8")) > max_bytes:
                    sub_chunks = cls._split_paragraph_by_sentences(p, max_bytes)
                    for sc in sub_chunks[:-1]:
                        chunks.append(sc)
                    if sub_chunks:
                        current_chunk = sub_chunks[-1]
                else:
                    current_chunk = p

        if current_chunk:
            chunks.append(current_chunk)

        return [c for c in chunks if c.strip()]

    @classmethod
    def _split_paragraph_by_sentences(cls, paragraph: str, max_bytes: int) -> List[str]:
        """Splits an oversized paragraph into sentences staying under max_bytes."""
        # Pattern protects [pause ...] tags while matching sentence endings (. ! ?)
        sentence_pattern = r"(?<=[.!?])\s+|(?<=\[pause long\])\s+|(?<=\[pause\])\s+"
        raw_sentences = re.split(sentence_pattern, paragraph)
        sentences = [s.strip() for s in raw_sentences if s.strip()]

        sub_chunks = []
        curr = ""

        for s in sentences:
            test = (curr + " " + s).strip() if curr else s
            if len(test.encode("utf-8")) <= max_bytes:
                curr = test
            else:
                if curr:
                    sub_chunks.append(curr)
                    curr = ""
                # If a single sentence exceeds max_bytes, split by words
                if len(s.encode("utf-8")) > max_bytes:
                    words = s.split()
                    w_chunk = ""
                    for w in words:
                        w_test = (w_chunk + " " + w).strip() if w_chunk else w
                        if len(w_test.encode("utf-8")) <= max_bytes:
                            w_chunk = w_test
                        else:
                            if w_chunk:
                                sub_chunks.append(w_chunk)
                            w_chunk = w
                    if w_chunk:
                        curr = w_chunk
                else:
                    curr = s

        if curr:
            sub_chunks.append(curr)

        return sub_chunks
