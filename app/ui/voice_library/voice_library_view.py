"""
Voice Library View for VYROX Voice Studio.
Visual gallery of all installed AI voices with language filtering (English & Kannada),
audition previews, and 1-click selection into Voice Studio.
"""
import os
import soundfile as sf
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QLineEdit, QScrollArea, QGridLayout, QComboBox
)
from PySide6.QtCore import Signal, Qt
from app.core.configuration import Configuration
from app.tts.voice_manager import VoiceManager
from app.tts.engine import TTSEngine
from app.audio.generator import SpeechGenerationWorker
from app.audio.player import AudioPlayer

class VoiceCard(QFrame):
    """Card widget representing an individual installed AI voice."""

    preview_requested = Signal(str)  # voice_id
    use_voice_requested = Signal(str)  # voice_id

    def __init__(self, voice_info: dict, parent=None):
        super().__init__(parent)
        self.voice_info = voice_info
        self.setProperty("class", "card")
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Top Row: Name and Language/Gender badges
        top_row = QHBoxLayout()
        lbl_name = QLabel(self.voice_info["name"])
        lbl_name.setProperty("class", "heading-2")
        top_row.addWidget(lbl_name)
        top_row.addStretch()

        lang_code = self.voice_info.get("language_code", "en")
        if self.voice_info.get("is_custom"):
            badge_lang = QLabel("🧬 Cloned")
            badge_lang.setStyleSheet("background-color: rgba(163, 113, 247, 0.25); color: #a371f7; border: 1px solid #8957e5; border-radius: 4px; padding: 2px 6px; font-size: 11px; font-weight: 700;")
        elif lang_code == "kn":
            badge_lang = QLabel("🇮🇳 Kannada")
            badge_lang.setStyleSheet("background-color: rgba(35, 134, 54, 0.25); color: #3fb950; border: 1px solid #238636; border-radius: 4px; padding: 2px 6px; font-size: 11px; font-weight: 700;")
        else:
            accent = self.voice_info.get("accent", "English")
            flag = "🇺🇸" if "American" in accent else ("🇬🇧" if "British" in accent else "🌐")
            badge_lang = QLabel(f"{flag} {accent}")
            badge_lang.setStyleSheet("background-color: rgba(31, 111, 235, 0.25); color: #58a6ff; border: 1px solid #1f6feb; border-radius: 4px; padding: 2px 6px; font-size: 11px; font-weight: 700;")
        top_row.addWidget(badge_lang)

        badge_gender = QLabel(self.voice_info["gender"])
        badge_gender.setProperty("class", "badge")
        top_row.addWidget(badge_gender)
        layout.addLayout(top_row)

        # Style description
        lbl_style = QLabel(f"🎙️  {self.voice_info['style']}")
        lbl_style.setStyleSheet("color: #a371f7; font-weight: 600; font-size: 12px;")
        layout.addWidget(lbl_style)

        # Voice Description / Purpose
        desc = self.voice_info.get("description", f"Natural {self.voice_info['gender']} voice.")
        lbl_desc = QLabel(desc)
        lbl_desc.setWordWrap(True)
        lbl_desc.setProperty("class", "muted")
        layout.addWidget(lbl_desc)

        layout.addSpacing(4)

        # Action Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_preview = QPushButton("▶ Preview")
        self.btn_preview.setProperty("class", "btn-secondary")
        self.btn_preview.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_preview.clicked.connect(lambda: self.preview_requested.emit(self.voice_info["id"]))

        self.btn_use = QPushButton("⚡ Use in Studio")
        self.btn_use.setProperty("class", "btn-primary")
        self.btn_use.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_use.clicked.connect(lambda: self.use_voice_requested.emit(self.voice_info["id"]))

        btn_row.addWidget(self.btn_preview)
        btn_row.addWidget(self.btn_use)
        layout.addLayout(btn_row)

class VoiceLibraryView(QWidget):
    """Grid view of installed voices with real-time filters and preview auditioning."""

    voice_selected_for_studio = Signal(str)  # voice_id
    status_message_requested = Signal(str, str)

    def __init__(self, voice_manager: VoiceManager, engine: TTSEngine, audio_player: AudioPlayer, parent=None):
        super().__init__(parent)
        self.voice_manager = voice_manager
        self.engine = engine
        self.player = audio_player
        self._preview_worker = None
        self._all_voices = []

        self._init_ui()
        self.refresh()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(20)

        # Header & Filter Toolbar
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        lbl_title = QLabel("Voice Library")
        lbl_title.setProperty("class", "heading-1")
        lbl_subtitle = QLabel("Browse, audition, and select from natural English and native Kannada (ಕನ್ನಡ) voices.")
        lbl_subtitle.setProperty("class", "muted")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # Search Bar
        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("🔍 Search voice name, style...")
        self.edit_search.setFixedWidth(220)
        self.edit_search.textChanged.connect(self._apply_filters)
        header_layout.addWidget(self.edit_search)

        # Language Filter
        self.combo_lang = QComboBox()
        self.combo_lang.addItems(["All Languages", "🇬🇧 English", "🇮🇳 Kannada (ಕನ್ನಡ)"])
        self.combo_lang.currentIndexChanged.connect(self._apply_filters)
        header_layout.addWidget(self.combo_lang)

        # Gender Filter
        self.combo_gender = QComboBox()
        self.combo_gender.addItems(["All Genders", "Female", "Male"])
        self.combo_gender.currentIndexChanged.connect(self._apply_filters)
        header_layout.addWidget(self.combo_gender)

        main_layout.addLayout(header_layout)

        # Scroll Area for Voice Cards Grid
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setStyleSheet("background-color: transparent;")

        self.grid_container = QWidget()
        self.grid_container.setStyleSheet("background-color: transparent;")
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setSpacing(16)
        self.grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        scroll_area.setWidget(self.grid_container)
        main_layout.addWidget(scroll_area)

    def refresh(self):
        """Loads all voices from VoiceManager."""
        self._all_voices = self.voice_manager.list_voices()
        self._apply_filters()

    def _apply_filters(self):
        query = self.edit_search.text().lower().strip()
        lang_filter = self.combo_lang.currentText()
        gender_filter = self.combo_gender.currentText()

        # Clear existing grid
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        filtered = []
        for v in self._all_voices:
            if query and (query not in v["name"].lower() and query not in v["style"].lower() and query not in v["id"].lower()):
                continue
            
            # Language filter
            if "English" in lang_filter and v.get("language_code") != "en":
                continue
            if "Kannada" in lang_filter and v.get("language_code") != "kn":
                continue

            # Gender filter
            if gender_filter != "All Genders" and v["gender"] != gender_filter:
                continue

            filtered.append(v)

        columns = 3
        for idx, voice in enumerate(filtered):
            card = VoiceCard(voice)
            card.preview_requested.connect(self._preview_voice)
            card.use_voice_requested.connect(self.voice_selected_for_studio.emit)
            row = idx // columns
            col = idx % columns
            self.grid_layout.addWidget(card, row, col)

    def _preview_voice(self, voice_id: str):
        """Auditions the chosen voice."""
        is_kn = self.engine.is_kannada_voice(voice_id)
        if "frifri" in voice_id.lower():
            if is_kn:
                preview_text = "ನಮಸ್ಕಾರ! ನಾನು ಫ್ರಿಫ್ರಿ. [pause short] ಇದು ನೈಸರ್ಗಿಕ ಸಂಭಾಷಣೆ ಮತ್ತು ಕಥೆ ಹೇಳುವ ಧ್ವನಿ."
            else:
                preview_text = "Hey there! I'm frifri. [pause short] Grab a cup of coffee, [pause] and let me tell you an engaging story."
        elif is_kn:
            preview_text = "ನಮಸ್ಕಾರ! ಇದು ವೈರಾಕ್ಸ್ ವಾಯ್ಸ್ ಸ್ಟುಡಿಯೋದ ನೈಸರ್ಗಿಕ ಕನ್ನಡ ಧ್ವನಿ."
        else:
            preview_text = "Hello! This is a preview of my voice in VYROX Voice Studio."

        self.status_message_requested.emit(f"Generating voice preview for {voice_id}...", "info")

        temp_dir = Configuration.get_instance().get_path("temp_dir")

        def on_done(res):
            audio = res.get("audio")
            sr = res.get("sample_rate", 24000)
            if audio is not None and len(audio) > 0:
                p = os.path.abspath(os.path.join(temp_dir, f"preview_{voice_id}.wav"))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                sf.write(p, audio, sr)
                self.player.load_audio(p)
                self.player.play()
                self.status_message_requested.emit(f"Playing preview for {voice_id}.", "success")

        def on_fail(err):
            self.status_message_requested.emit(f"Preview error: {err}", "error")

        self._preview_worker = SpeechGenerationWorker(
            engine=self.engine,
            script=preview_text,
            voice=voice_id,
            speed=1.0,
            model_name="kokoro-v1.0.onnx",
            language="kn" if is_kn else "en",
            temp_dir=temp_dir
        )
        self._preview_worker.generation_finished.connect(on_done)
        self._preview_worker.generation_failed.connect(on_fail)
        self._preview_worker.start()
