"""
Voice Studio View for VYROX Voice Studio.
The primary workstation where creators paste YouTube scripts, customize voice parameters,
generate speech asynchronously, listen to playback, and export high quality audio.
"""
import os
import subprocess
from typing import Optional
import soundfile as sf
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QPlainTextEdit, QComboBox, QSlider, QProgressBar, QFileDialog,
    QApplication, QSplitter, QMessageBox, QScrollArea
)
from PySide6.QtCore import Signal, Qt, QTimer
from app.core.configuration import Configuration
from app.tts.engine import TTSEngine
from app.tts.voice_manager import VoiceManager
from app.tts.model_manager import ModelManager
from app.tts.text_preprocessor import TextPreprocessor
from app.audio.generator import SpeechGenerationWorker
from app.audio.player import AudioPlayer
from app.audio.exporter import AudioExporter
from app.projects.project_manager import ProjectManager
from app.utils.file_utils import format_duration, sanitize_filename

class StudioView(QWidget):
    """The primary Voice Studio workspace."""

    status_message_requested = Signal(str, str)  # message, level

    def __init__(
        self,
        engine: TTSEngine,
        voice_manager: VoiceManager,
        model_manager: ModelManager,
        project_manager: ProjectManager,
        audio_player: AudioPlayer,
        parent=None
    ):
        super().__init__(parent)
        self.engine = engine
        self.voice_manager = voice_manager
        self.model_manager = model_manager
        self.project_manager = project_manager
        self.player = audio_player
        
        self.active_worker: Optional[SpeechGenerationWorker] = None
        self._current_audio_data = None
        self._current_audio_path = None
        self._preview_worker: Optional[SpeechGenerationWorker] = None
        self._current_language: str = "en"

        self._init_ui()
        self._populate_controls()
        self._connect_signals()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 20, 28, 20)
        main_layout.setSpacing(16)

        # Top Bar: Project Name & Quick Actions
        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)

        self.lbl_project_title = QLabel("Untitled Project")
        self.lbl_project_title.setProperty("class", "heading-1")
        top_bar.addWidget(self.lbl_project_title)
        top_bar.addStretch()

        self.btn_save = QPushButton("💾 Save Project")
        self.btn_save.setProperty("class", "btn-secondary")
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        
        self.btn_clear = QPushButton("🗑️ Clear Script")
        self.btn_clear.setProperty("class", "btn-secondary")
        self.btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_paste = QPushButton("📋 Paste Clipboard")
        self.btn_paste.setProperty("class", "btn-secondary")
        self.btn_paste.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_export_top = QPushButton("📥 Export Audio...")
        self.btn_export_top.setProperty("class", "btn-success")
        self.btn_export_top.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_top.setToolTip("Export generated speech to MP3 or WAV at any location on your PC")

        top_bar.addWidget(self.btn_paste)
        top_bar.addWidget(self.btn_clear)
        top_bar.addWidget(self.btn_save)
        top_bar.addWidget(self.btn_export_top)
        main_layout.addLayout(top_bar)

        # Content Area: Script Editor (Left) & Controls Panel (Right)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(8)

        # Left: Script Editor Panel
        editor_card = QFrame()
        editor_card.setProperty("class", "card")
        editor_layout = QVBoxLayout(editor_card)
        editor_layout.setContentsMargins(16, 16, 16, 16)
        editor_layout.setSpacing(10)

        editor_hdr = QHBoxLayout()
        lbl_script = QLabel("Script Editor")
        lbl_script.setProperty("class", "heading-2")
        editor_hdr.addWidget(lbl_script)
        editor_hdr.addStretch()

        # Word & Char counts
        self.lbl_stats = QLabel("0 words  •  0 characters  •  Est. 0:00")
        self.lbl_stats.setProperty("class", "badge")
        editor_hdr.addWidget(self.lbl_stats)
        editor_layout.addLayout(editor_hdr)

        # Natural Pause Quick-Insert Toolbar
        pause_bar = QHBoxLayout()
        pause_bar.setSpacing(6)
        lbl_pause = QLabel("Natural Pauses:")
        lbl_pause.setStyleSheet("color: #8b949e; font-size: 11px; font-weight: 600;")
        pause_bar.addWidget(lbl_pause)

        self.btn_pause_short = QPushButton("+ [pause short] (200ms)")
        self.btn_pause_short.setToolTip("Inserts a subtle micro-pause (ideal for commas or quick breath transitions)")
        self.btn_pause_short.setStyleSheet("font-size: 11px; padding: 2px 8px; background-color: #21262d; color: #58a6ff; border: 1px solid #30363d; border-radius: 4px;")
        self.btn_pause_short.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pause_short.clicked.connect(lambda: self._insert_pause_tag("[pause short]"))

        self.btn_pause_med = QPushButton("+ [pause] (500ms)")
        self.btn_pause_med.setToolTip("Inserts a natural sentence breath pause (400ms–600ms)")
        self.btn_pause_med.setStyleSheet("font-size: 11px; padding: 2px 8px; background-color: #21262d; color: #a371f7; border: 1px solid #30363d; border-radius: 4px;")
        self.btn_pause_med.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pause_med.clicked.connect(lambda: self._insert_pause_tag("[pause]"))

        self.btn_pause_long = QPushButton("+ [pause long] (800ms)")
        self.btn_pause_long.setToolTip("Inserts a dramatic section or topic reset pause (700ms–900ms)")
        self.btn_pause_long.setStyleSheet("font-size: 11px; padding: 2px 8px; background-color: #21262d; color: #3fb950; border: 1px solid #30363d; border-radius: 4px;")
        self.btn_pause_long.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pause_long.clicked.connect(lambda: self._insert_pause_tag("[pause long]"))

        pause_bar.addWidget(self.btn_pause_short)
        pause_bar.addWidget(self.btn_pause_med)
        pause_bar.addWidget(self.btn_pause_long)
        pause_bar.addStretch()
        editor_layout.addLayout(pause_bar)

        self.text_editor = QPlainTextEdit()
        self.text_editor.setPlaceholderText("Paste or write your full YouTube video script here...\n\nVYROX Voice Studio will automatically break your script into natural sentence chunks and synthesize continuous, seamless human-like AI audio.")
        editor_layout.addWidget(self.text_editor)
        splitter.addWidget(editor_card)

        # Right: Voice & Audio Settings Panel wrapped in smooth scroll area
        controls_scroll = QScrollArea()
        controls_scroll.setWidgetResizable(True)
        controls_scroll.setFrameShape(QFrame.Shape.NoFrame)
        controls_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        controls_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        controls_scroll.setStyleSheet("background-color: transparent; border: none;")
        controls_scroll.setFixedWidth(375)

        controls_card = QFrame()
        controls_card.setProperty("class", "card")
        controls_layout = QVBoxLayout(controls_card)
        controls_layout.setContentsMargins(14, 14, 14, 14)
        controls_layout.setSpacing(10)

        lbl_settings = QLabel("Speech Configuration")
        lbl_settings.setProperty("class", "heading-2")
        controls_layout.addWidget(lbl_settings)

        # Language Selection Toggle (English / Kannada)
        controls_layout.addWidget(QLabel("Language Engine:"))
        lang_btn_row = QHBoxLayout()
        lang_btn_row.setSpacing(6)

        self.btn_lang_en = QPushButton("🇬🇧 English")
        self.btn_lang_en.setCheckable(True)
        self.btn_lang_en.setChecked(True)
        self.btn_lang_en.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lang_en.setStyleSheet("font-weight: 600; padding: 6px 12px; background-color: #6366f1; color: white; border-radius: 6px;")

        self.btn_lang_kn = QPushButton("🇮🇳 Kannada (ಕನ್ನಡ)")
        self.btn_lang_kn.setCheckable(True)
        self.btn_lang_kn.setChecked(False)
        self.btn_lang_kn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lang_kn.setStyleSheet("font-weight: 600; padding: 6px 12px; background-color: #21262d; color: #8b949e; border-radius: 6px;")

        lang_btn_row.addWidget(self.btn_lang_en)
        lang_btn_row.addWidget(self.btn_lang_kn)
        controls_layout.addLayout(lang_btn_row)

        # Voice Selector
        controls_layout.addWidget(QLabel("AI Voice:"))
        voice_row = QHBoxLayout()
        self.combo_voices = QComboBox()
        self.btn_voice_preview = QPushButton("▶ Preview")
        self.btn_voice_preview.setFixedWidth(85)
        self.btn_voice_preview.setCursor(Qt.CursorShape.PointingHandCursor)
        voice_row.addWidget(self.combo_voices, 1)
        voice_row.addWidget(self.btn_voice_preview)
        controls_layout.addLayout(voice_row)

        # Voice Style Description Label
        self.lbl_voice_desc = QLabel("Style: Warm & Natural Narrator")
        self.lbl_voice_desc.setProperty("class", "muted")
        controls_layout.addWidget(self.lbl_voice_desc)

        # Speech Speed Slider
        speed_header = QHBoxLayout()
        speed_header.addWidget(QLabel("Speaking Speed:"))
        self.lbl_speed_val = QLabel("1.00x")
        self.lbl_speed_val.setStyleSheet("font-weight: 700; color: #a371f7;")
        speed_header.addStretch()
        speed_header.addWidget(self.lbl_speed_val)

        btn_reset_speed = QPushButton("↺")
        btn_reset_speed.setFixedSize(24, 24)
        btn_reset_speed.setToolTip("Reset to 1.00x")
        btn_reset_speed.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_reset_speed.clicked.connect(lambda: self.slider_speed.setValue(100))
        speed_header.addWidget(btn_reset_speed)
        controls_layout.addLayout(speed_header)

        self.slider_speed = QSlider(Qt.Orientation.Horizontal)
        self.slider_speed.setRange(50, 200)  # 0.5x to 2.0x
        self.slider_speed.setValue(100)
        self.slider_speed.setCursor(Qt.CursorShape.PointingHandCursor)
        controls_layout.addWidget(self.slider_speed)

        # AI Model Selection
        controls_layout.addWidget(QLabel("AI Engine Model:"))
        self.combo_models = QComboBox()
        controls_layout.addWidget(self.combo_models)

        controls_layout.addSpacing(4)

        # Generation Status & Progress Section
        self.lbl_progress = QLabel("Ready to generate")
        self.lbl_progress.setProperty("class", "muted")
        controls_layout.addWidget(self.lbl_progress)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        controls_layout.addWidget(self.progress_bar)

        # Action Buttons
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)

        self.btn_generate = QPushButton("⚡ Generate Speech")
        self.btn_generate.setProperty("class", "btn-primary")
        self.btn_generate.setFixedHeight(42)
        self.btn_generate.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setProperty("class", "btn-danger")
        self.btn_cancel.setFixedHeight(42)
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)

        btn_box.addWidget(self.btn_generate, 2)
        btn_box.addWidget(self.btn_cancel, 1)
        controls_layout.addLayout(btn_box)

        # Dedicated Audio Export & Extract Card
        export_card = QFrame()
        export_card.setStyleSheet("background-color: #0d1117; border: 1px solid #30363d; border-radius: 8px; padding: 10px; margin-top: 4px;")
        export_vbox = QVBoxLayout(export_card)
        export_vbox.setContentsMargins(10, 10, 10, 10)
        export_vbox.setSpacing(8)

        lbl_exp_title = QLabel("EXTRACT & EXPORT AUDIO")
        lbl_exp_title.setStyleSheet("font-size: 11px; font-weight: 700; color: #a371f7; letter-spacing: 1px;")
        export_vbox.addWidget(lbl_exp_title)

        lbl_exp_desc = QLabel("Save your generated voiceover to any folder on your computer:")
        lbl_exp_desc.setProperty("class", "muted")
        export_vbox.addWidget(lbl_exp_desc)

        exp_btns = QHBoxLayout()
        exp_btns.setSpacing(8)
        self.btn_export_mp3 = QPushButton("📥 Export MP3...")
        self.btn_export_mp3.setProperty("class", "btn-success")
        self.btn_export_mp3.setFixedHeight(38)
        self.btn_export_mp3.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_mp3.setToolTip("Choose location in File Explorer and save as MP3")

        self.btn_export_wav = QPushButton("📥 Export WAV...")
        self.btn_export_wav.setProperty("class", "btn-secondary")
        self.btn_export_wav.setFixedHeight(38)
        self.btn_export_wav.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_wav.setToolTip("Choose location in File Explorer and save as lossless WAV")

        exp_btns.addWidget(self.btn_export_mp3)
        exp_btns.addWidget(self.btn_export_wav)
        export_vbox.addLayout(exp_btns)

        controls_layout.addWidget(export_card)
        controls_layout.addStretch()

        controls_scroll.setWidget(controls_card)
        splitter.addWidget(controls_scroll)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        main_layout.addWidget(splitter)

    def _populate_controls(self):
        self._set_language("en")

    def _set_language(self, lang_code: str):
        """Switches active TTS language engine between English ('en') and Kannada ('kn')."""
        self._current_language = lang_code
        is_en = (lang_code == "en")

        # Update button styling
        self.btn_lang_en.setChecked(is_en)
        self.btn_lang_kn.setChecked(not is_en)
        if is_en:
            self.btn_lang_en.setStyleSheet("font-weight: 600; padding: 6px 12px; background-color: #6366f1; color: white; border-radius: 6px;")
            self.btn_lang_kn.setStyleSheet("font-weight: 600; padding: 6px 12px; background-color: #21262d; color: #8b949e; border-radius: 6px;")
        else:
            self.btn_lang_en.setStyleSheet("font-weight: 600; padding: 6px 12px; background-color: #21262d; color: #8b949e; border-radius: 6px;")
            self.btn_lang_kn.setStyleSheet("font-weight: 600; padding: 6px 12px; background-color: #e11d48; color: white; border-radius: 6px;")

        # Populate Voices for this language
        self.combo_voices.blockSignals(True)
        self.combo_voices.clear()
        voices = self.voice_manager.list_voices(filter_language=lang_code)
        for v in voices:
            native_str = f" - {v.get('native_name')}" if v.get('native_name') else ""
            self.combo_voices.addItem(f"{v['name']}{native_str} ({v['gender']})", v['id'])
        self.combo_voices.blockSignals(False)

        # Select default voice
        default_voice = "af_bella" if is_en else "kn_deepa"
        index = self.combo_voices.findData(default_voice)
        if index >= 0:
            self.combo_voices.setCurrentIndex(index)
        elif self.combo_voices.count() > 0:
            self.combo_voices.setCurrentIndex(0)
        self._on_voice_changed(self.combo_voices.currentIndex())

        # Populate Models for this language
        self.combo_models.blockSignals(True)
        self.combo_models.clear()
        models = self.model_manager.list_available_models(language=lang_code)
        for m in models:
            self.combo_models.addItem(m['display_name'], m['filename'])
        self.combo_models.blockSignals(False)

        # Update estimated duration stats
        self._update_script_stats()

    def _connect_signals(self):
        self.btn_lang_en.clicked.connect(lambda: self._set_language("en"))
        self.btn_lang_kn.clicked.connect(lambda: self._set_language("kn"))
        self.text_editor.textChanged.connect(self._update_script_stats)
        self.combo_voices.currentIndexChanged.connect(self._on_voice_changed)
        self.btn_voice_preview.clicked.connect(self._on_preview_voice)
        self.slider_speed.valueChanged.connect(self._on_speed_slider_changed)
        
        self.btn_paste.clicked.connect(self._paste_from_clipboard)
        self.btn_clear.clicked.connect(self._clear_script)
        self.btn_save.clicked.connect(self._save_project)
        
        self.btn_generate.clicked.connect(self._start_generation)
        self.btn_cancel.clicked.connect(self._cancel_generation)
        self.btn_export_top.clicked.connect(self._prompt_export_choice)
        self.btn_export_mp3.clicked.connect(lambda: self.export_audio("mp3"))
        self.btn_export_wav.clicked.connect(lambda: self.export_audio("wav"))

    def _on_speed_slider_changed(self, value: int):
        speed = value / 100.0
        self.lbl_speed_val.setText(f"{speed:.2f}x")
        self._update_script_stats()

    def _on_voice_changed(self, index: int):
        voice_id = self.combo_voices.currentData()
        if voice_id:
            info = self.voice_manager.get_voice_info(voice_id)
            self.lbl_voice_desc.setText(f"Style: {info.get('style', 'Natural Voice')}")

    def _update_script_stats(self):
        text = self.text_editor.toPlainText()
        is_kannada = TextPreprocessor.is_kannada_text(text)
        
        # Auto-detect language if user types/pastes Kannada text while in English mode
        if is_kannada and self._current_language != "kn":
            self._set_language("kn")
            self.status_message_requested.emit("Detected Kannada script — switched to Kannada voice engine (ಕನ್ನಡ).", "info")

        words = TextPreprocessor.get_word_count(text)
        chars = TextPreprocessor.get_char_count(text)
        speed = self.slider_speed.value() / 100.0
        is_kn = (self._current_language == "kn" or is_kannada)
        est_sec = TextPreprocessor.estimate_duration_seconds(text, speed=speed, is_kannada=is_kn)
        self.lbl_stats.setText(f"{words} words  •  {chars} characters  •  Est. {format_duration(est_sec)}")

    def _paste_from_clipboard(self):
        clipboard = QApplication.clipboard()
        text = clipboard.text()
        if text:
            self.text_editor.appendPlainText(text)
            self.status_message_requested.emit("Pasted script from clipboard.", "info")

    def _insert_pause_tag(self, tag: str):
        """Inserts a natural pause tag at current cursor position in the script editor."""
        cursor = self.text_editor.textCursor()
        cursor.insertText(f" {tag} ")
        self.text_editor.setFocus()

    def _clear_script(self):
        self.text_editor.clear()
        self.progress_bar.setValue(0)
        self.lbl_progress.setText("Script cleared.")

    def _save_project(self):
        script = self.text_editor.toPlainText()
        voice = self.combo_voices.currentData() or "af_bella"
        speed = self.slider_speed.value() / 100.0
        p = self.project_manager.save_current_project(
            script=script,
            voice=voice,
            speed=speed
        )
        self.status_message_requested.emit(f"Project '{p.name}' saved.", "success")

        # If audio is generated, offer to extract and save it to the user's chosen folder
        has_audio = (self._current_audio_data is not None) or (
            self._current_audio_path and os.path.exists(self._current_audio_path)
        )
        if has_audio:
            box = QMessageBox(self)
            box.setWindowTitle("Project Saved")
            box.setText(f"Project '{p.name}' and script settings have been saved.")
            box.setInformativeText("Would you also like to export your audio (MP3/WAV) to a folder on your computer?")
            btn_export = box.addButton("📥 Export Audio...", QMessageBox.ButtonRole.ActionRole)
            btn_close = box.addButton("Done", QMessageBox.ButtonRole.AcceptRole)
            box.setDefaultButton(btn_export)
            box.setIcon(QMessageBox.Icon.Information)
            box.exec()

            if box.clickedButton() == btn_export:
                self._prompt_export_choice()

    def load_project(self, project_id: str):
        """Loads a project into the Voice Studio."""
        if not project_id:
            return
        p = self.project_manager.open_project(project_id)
        self.lbl_project_title.setText(p.name)
        self.text_editor.setPlainText(p.script)
        
        # Switch language if voice belongs to a specific language
        voice_info = self.voice_manager.get_voice_info(p.voice)
        voice_lang = voice_info.get("language", "en")
        if voice_lang != self._current_language:
            self._set_language(voice_lang)

        # Select voice
        idx = self.combo_voices.findData(p.voice)
        if idx >= 0:
            self.combo_voices.setCurrentIndex(idx)
            
        # Select speed
        speed_val = int(p.speed * 100)
        self.slider_speed.setValue(speed_val)

        # If previous audio exists, load into player
        if p.last_audio_path and os.path.exists(p.last_audio_path):
            self.player.load_audio(p.last_audio_path)
            self._current_audio_path = p.last_audio_path

        self.status_message_requested.emit(f"Loaded project: {p.name}", "info")

    def set_voice(self, voice_id: str):
        """Sets the selected voice from external action (e.g. Voice Library)."""
        voice_info = self.voice_manager.get_voice_info(voice_id)
        voice_lang = voice_info.get("language", "en")
        if voice_lang != self._current_language:
            self._set_language(voice_lang)
        idx = self.combo_voices.findData(voice_id)
        if idx >= 0:
            self.combo_voices.setCurrentIndex(idx)

    def _on_preview_voice(self):
        """Generates and plays a quick voice preview sentence."""
        voice_id = self.combo_voices.currentData()
        if not voice_id:
            return

        is_kn = (self._current_language == "kn")
        if is_kn:
            preview_text = "ನಮಸ್ಕಾರ! ಇದು ವೈರಾಕ್ಸ್ ವಾಯ್ಸ್ ಸ್ಟುಡಿಯೋದ ನೈಸರ್ಗಿಕ ಕನ್ನಡ ಧ್ವನಿ."
            model_name = "indic-tiny-tts-kannada"
        else:
            preview_text = "Hello! This is a preview of my voice in VYROX Voice Studio."
            model_name = self.combo_models.currentData() or "kokoro-v1.0.onnx"

        speed = self.slider_speed.value() / 100.0

        self.btn_voice_preview.setEnabled(False)
        self.btn_voice_preview.setText("Loading...")

        temp_dir = Configuration.get_instance().get_path("temp_dir")

        def on_preview_done(result):
            self.btn_voice_preview.setEnabled(True)
            self.btn_voice_preview.setText("▶ Preview")
            audio = result.get("audio")
            sr = result.get("sample_rate", 24000)
            if audio is not None and len(audio) > 0:
                preview_path = os.path.abspath(os.path.join(temp_dir, f"preview_{voice_id}.wav"))
                os.makedirs(os.path.dirname(preview_path), exist_ok=True)
                sf.write(preview_path, audio, sr)
                self.player.load_audio(preview_path)
                self.player.play()

        def on_preview_failed(err):
            self.btn_voice_preview.setEnabled(True)
            self.btn_voice_preview.setText("▶ Preview")
            self.status_message_requested.emit(f"Preview failed: {err}", "error")

        self._preview_worker = SpeechGenerationWorker(
            engine=self.engine,
            script=preview_text,
            voice=voice_id,
            speed=speed,
            model_name=model_name,
            language=self._current_language,
            temp_dir=temp_dir
        )
        self._preview_worker.generation_finished.connect(on_preview_done)
        self._preview_worker.generation_failed.connect(on_preview_failed)
        self._preview_worker.start()

    def _start_generation(self):
        """Begins asynchronous long-script generation."""
        script = self.text_editor.toPlainText().strip()
        valid, msg = TextPreprocessor.validate_script(script)
        if not valid:
            self.status_message_requested.emit(msg, "warning")
            return

        voice = self.combo_voices.currentData() or ("af_bella" if self._current_language == "en" else "kn_deepa")
        speed = self.slider_speed.value() / 100.0
        model_name = self.combo_models.currentData() or ("kokoro-v1.0.onnx" if self._current_language == "en" else "indic-tiny-tts-kannada")

        # Update UI state
        self.btn_generate.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.progress_bar.setValue(0)
        lang_label = "Kannada (ಕನ್ನಡ)" if self._current_language == "kn" else "English"
        self.lbl_progress.setText(f"Starting {lang_label} sentence-aware chunk generation...")

        self.active_worker = SpeechGenerationWorker(
            engine=self.engine,
            script=script,
            voice=voice,
            speed=speed,
            model_name=model_name,
            language=self._current_language,
            temp_dir="data/temporary"
        )

        self.active_worker.progress_updated.connect(self._on_generation_progress)
        self.active_worker.generation_finished.connect(self._on_generation_finished)
        self.active_worker.generation_failed.connect(self._on_generation_failed)
        self.active_worker.generation_cancelled.connect(self._on_generation_cancelled)
        self.active_worker.start()

        self.active_worker.progress_updated.connect(self._on_generation_progress)
        self.active_worker.generation_finished.connect(self._on_generation_finished)
        self.active_worker.generation_failed.connect(self._on_generation_failed)
        self.active_worker.generation_cancelled.connect(self._on_generation_cancelled)
        self.active_worker.start()

    def _on_generation_progress(self, current: int, total: int, msg: str):
        if total > 0:
            pct = int((current / total) * 100)
            self.progress_bar.setValue(pct)
        self.lbl_progress.setText(msg)

    def _on_generation_finished(self, result: dict):
        self.btn_generate.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.progress_bar.setValue(100)
        
        audio = result.get("audio")
        sr = result.get("sample_rate", 24000)
        dur = result.get("duration", 0.0)
        elapsed = result.get("elapsed_sec", 0.0)
        rtf = result.get("real_time_factor", 0.0)

        self._current_audio_data = audio
        
        # Save master audio to application generated_audio folder (both WAV and MP3)
        proj_name = self.project_manager.active_project.name if self.project_manager.active_project else "Voiceover"
        clean_name = sanitize_filename(proj_name)
        base_filename = f"{clean_name}_{int(elapsed)}"
        out_dir = Configuration.get_instance().get_path("generated_audio_dir")
        os.makedirs(out_dir, exist_ok=True)

        out_wav_path = os.path.join(out_dir, f"{base_filename}.wav")
        out_mp3_path = os.path.join(out_dir, f"{base_filename}.mp3")

        AudioExporter.export_wav(audio, out_wav_path, sr)
        try:
            AudioExporter.export_mp3(audio, out_mp3_path, sr)
            primary_path = out_mp3_path
            primary_fmt = "mp3"
        except Exception:
            primary_path = out_wav_path
            primary_fmt = "wav"

        self._current_audio_path = primary_path

        # Update project record
        self.project_manager.save_current_project(
            last_audio_path=primary_path,
            duration=dur,
            status="completed"
        )

        # Record in Audio History
        voice = self.combo_voices.currentData() or "af_bella"
        speed = self.slider_speed.value() / 100.0
        self.project_manager.record_generated_audio(
            title=proj_name,
            file_path=primary_path,
            format_type=primary_fmt,
            duration=dur,
            voice=voice,
            speed=speed
        )

        # Load into Audio Player
        self.player.load_audio(primary_path)
        self.player.play()

        msg = f"Speech generation complete! {dur:.1f}s audio generated in {elapsed:.1f}s (RTF: {rtf:.2f}x)."
        self.lbl_progress.setText(msg)
        self.status_message_requested.emit(msg, "success")

    def _on_generation_failed(self, error_msg: str):
        self.btn_generate.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.lbl_progress.setText(f"Generation failed: {error_msg}")
        self.status_message_requested.emit(f"Speech generation error: {error_msg}", "error")

    def _on_generation_cancelled(self):
        self.btn_generate.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.lbl_progress.setText("Generation cancelled by user.")
        self.status_message_requested.emit("Generation cancelled.", "warning")

    def _cancel_generation(self):
        if self.active_worker and self.active_worker.isRunning():
            self.lbl_progress.setText("Cancelling...")
            self.active_worker.cancel()

    def _prompt_export_choice(self):
        """Presents a choice between MP3 and WAV export formats."""
        if self._current_audio_data is None:
            candidate_path = self._current_audio_path
            if not candidate_path and self.project_manager.active_project:
                candidate_path = self.project_manager.active_project.last_audio_path
            if candidate_path and os.path.exists(candidate_path):
                try:
                    data, sr = sf.read(candidate_path)
                    self._current_audio_data = data
                except Exception:
                    pass

        if self._current_audio_data is None:
            QMessageBox.warning(
                self,
                "No Generated Audio",
                "Please generate speech from your script first before extracting or exporting audio."
            )
            self.status_message_requested.emit("No generated audio to export. Generate speech first.", "warning")
            return

        choice_box = QMessageBox(self)
        choice_box.setWindowTitle("Extract & Export Voiceover")
        choice_box.setText("Choose your preferred audio export format:")
        choice_box.setInformativeText(
            "• MP3: High quality compressed audio (recommended for YouTube & Podcasts)\n"
            "• WAV: Uncompressed 24kHz lossless studio master audio"
        )
        btn_mp3 = choice_box.addButton("📥 Export as MP3", QMessageBox.ButtonRole.AcceptRole)
        btn_wav = choice_box.addButton("📥 Export as WAV", QMessageBox.ButtonRole.AcceptRole)
        btn_cancel = choice_box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        choice_box.setDefaultButton(btn_mp3)
        choice_box.setIcon(QMessageBox.Icon.Question)
        choice_box.exec()

        if choice_box.clickedButton() == btn_mp3:
            self.export_audio("mp3")
        elif choice_box.clickedButton() == btn_wav:
            self.export_audio("wav")

    def export_audio(self, fmt: str = "mp3"):
        """Prompts user to select a location in File Manager and exports audio."""
        if self._current_audio_data is None:
            candidate_path = self._current_audio_path
            if not candidate_path and self.project_manager.active_project:
                candidate_path = self.project_manager.active_project.last_audio_path
            
            if candidate_path and os.path.exists(candidate_path):
                try:
                    data, sr = sf.read(candidate_path)
                    self._current_audio_data = data
                except Exception:
                    pass

        if self._current_audio_data is None:
            QMessageBox.warning(
                self,
                "No Generated Audio",
                "Please generate speech from your script first before extracting or exporting audio."
            )
            self.status_message_requested.emit("No generated audio to export. Generate speech first.", "warning")
            return

        fmt = fmt.lower().strip()
        proj_name = self.project_manager.active_project.name if self.project_manager.active_project else "voiceover"
        default_filename = f"{sanitize_filename(proj_name)}.{fmt}"
        
        music_dir = os.path.join(os.path.expanduser("~"), "Music")
        if not os.path.exists(music_dir):
            music_dir = os.path.expanduser("~")
        default_target = os.path.join(music_dir, default_filename)

        filter_str = "MP3 Audio (*.mp3);;All Files (*.*)" if fmt == "mp3" else "WAV Audio (*.wav);;All Files (*.*)"
        dest_path, _ = QFileDialog.getSaveFileName(
            self,
            f"Save {fmt.upper()} Voiceover to Your Computer",
            default_target,
            filter_str
        )
        if not dest_path:
            return

        if not dest_path.lower().endswith(f".{fmt}"):
            dest_path += f".{fmt}"

        try:
            if fmt == "mp3":
                AudioExporter.export_mp3(self._current_audio_data, dest_path, sample_rate=24000)
            else:
                AudioExporter.export_wav(self._current_audio_data, dest_path, sample_rate=24000)

            # Success confirmation dialog with direct button to Open in Explorer
            success_box = QMessageBox(self)
            success_box.setWindowTitle("Export Successful")
            success_box.setText(f"Audio successfully saved to your computer!")
            success_box.setInformativeText(f"File: {os.path.basename(dest_path)}\nLocation:\n{dest_path}")
            btn_open_folder = success_box.addButton("📁 Open in File Explorer", QMessageBox.ButtonRole.ActionRole)
            btn_ok = success_box.addButton("Done", QMessageBox.ButtonRole.AcceptRole)
            success_box.setDefaultButton(btn_open_folder)
            success_box.setIcon(QMessageBox.Icon.Information)
            success_box.exec()

            if success_box.clickedButton() == btn_open_folder:
                clean_path = os.path.normpath(os.path.abspath(dest_path))
                subprocess.Popen(f'explorer /select,"{clean_path}"')

            self.status_message_requested.emit(f"Successfully exported {fmt.upper()} to {os.path.basename(dest_path)}", "success")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", f"Could not export audio:\n{str(e)}")
            self.status_message_requested.emit(f"Export failed: {e}", "error")
