"""
Voice Clone View for VYROX Voice Studio.
Provides a 30-second calibration script, .wav/.mp3 upload, OpenVoice V2 speaker
embedding extraction in a background QThread, and management of saved custom voices.
"""
import os
import soundfile as sf
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QLineEdit, QComboBox, QFileDialog, QPlainTextEdit, QScrollArea,
    QProgressBar, QApplication, QMessageBox
)
from PySide6.QtCore import Signal, Qt, QThread

from app.core.configuration import Configuration
from app.tts.voice_manager import VoiceManager
from app.tts.voice_cloner import VoiceCloner
from app.tts.engine import TTSEngine
from app.audio.player import AudioPlayer
from app.audio.generator import SpeechGenerationWorker


CALIBRATION_SCRIPT = (
    "Hey everyone, welcome back to Codvexa Vyrox! Today, we're going to explore "
    "how an API connects to a modern database — and why security matters from day one.\n\n"
    "Have you ever wondered why some systems respond instantly, while others slow down under load? "
    "Whether we're inspecting JSON payloads, checking Wireshark packets, or testing authentication, "
    "every tiny detail counts. Take a deep breath, stay curious, and let's walk through each step "
    "together clearly, calmly, and with confidence."
)


class _CloneWorker(QThread):
    finished_meta = Signal(dict)
    failed = Signal(str)

    def __init__(self, cloner: VoiceCloner, engine: TTSEngine, name: str, audio_path: str, lang: str, gender: str):
        super().__init__()
        self.cloner = cloner
        self.engine = engine
        self.name = name
        self.audio_path = audio_path
        self.lang = lang
        self.gender = gender

    def run(self):
        try:
            kokoro = self.engine.load_model() if self.lang == "en" else None
            meta = self.cloner.create_cloned_voice(
                character_name=self.name,
                audio_path=self.audio_path,
                language_code=self.lang,
                gender=self.gender,
                kokoro=kokoro,
            )
            self.finished_meta.emit(meta)
        except Exception as e:
            self.failed.emit(str(e))


class _DownloadConverterWorker(QThread):
    progress = Signal(int, str)
    finished_ok = Signal()
    failed = Signal(str)

    def __init__(self, cloner: VoiceCloner):
        super().__init__()
        self.cloner = cloner

    def run(self):
        try:
            self.cloner.download_openvoice_v2(
                progress_callback=lambda pct, msg: self.progress.emit(pct, msg)
            )
            self.finished_ok.emit()
        except Exception as e:
            self.failed.emit(str(e))


class VoiceCloneView(QWidget):
    """Voice Clone Studio tab for creating and managing OpenVoice V2 cloned voices."""

    voice_created = Signal(str)
    voice_deleted = Signal(str)
    voice_selected_for_studio = Signal(str)
    status_message_requested = Signal(str, str)

    def __init__(
        self,
        config: Configuration,
        voice_manager: VoiceManager,
        tts_engine: TTSEngine,
        audio_player: AudioPlayer,
        parent=None,
    ):
        super().__init__(parent)
        self.config = config
        self.voice_manager = voice_manager
        self.engine = tts_engine
        self.player = audio_player
        self.cloner = VoiceCloner(
            models_dir=self.config.get_path("models_dir"),
            custom_voices_dir=self.config.get_path("custom_voices_dir"),
        )
        self._selected_audio_path: str = ""
        self._clone_worker = None
        self._dl_worker = None
        self._preview_worker = None

        self._init_ui()
        self._connect_signals()
        self.refresh()

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background-color: transparent; border: none;")

        container = QWidget()
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(28, 24, 28, 24)
        main_layout.setSpacing(18)

        # Header
        header_row = QHBoxLayout()
        title_col = QVBoxLayout()
        lbl_title = QLabel("🧬 Voice Clone Studio (OpenVoice V2)")
        lbl_title.setProperty("class", "heading-1")
        lbl_sub = QLabel("Record a 30-second sample, extract your vocal tone-color embedding, and use it across Studio.")
        lbl_sub.setProperty("class", "muted")
        title_col.addWidget(lbl_title)
        title_col.addWidget(lbl_sub)
        header_row.addLayout(title_col, 1)

        self.lbl_engine_status = QLabel("Checking OpenVoice V2...")
        self.btn_download_weights = QPushButton("⬇ Download OpenVoice V2 (~125 MB)")
        self.btn_download_weights.setProperty("class", "btn-secondary")
        self.btn_download_weights.setCursor(Qt.CursorShape.PointingHandCursor)
        header_row.addWidget(self.lbl_engine_status)
        header_row.addWidget(self.btn_download_weights)
        main_layout.addLayout(header_row)

        self.dl_progress = QProgressBar()
        self.dl_progress.setVisible(False)
        main_layout.addWidget(self.dl_progress)

        # Two-column top layout: Calibration Script + Upload Form
        top_row = QHBoxLayout()
        top_row.setSpacing(16)

        card_style = (
            "QFrame#clone-card { background-color: #161922; border: 1px solid #2A2F3D; border-radius: 12px; }"
        )
        input_style = (
            "QLineEdit { background-color: #11131A; border: 1px solid #2A2F3D; border-radius: 8px; "
            "padding: 8px 12px; color: #f0f6fc; font-size: 13px; }"
            "QLineEdit:focus { border-color: #7C5CFF; }"
        )
        combo_style = (
            "QComboBox { background-color: #11131A; border: 1px solid #2A2F3D; border-radius: 8px; "
            "padding: 8px 30px 8px 12px; color: #f0f6fc; font-size: 13px; min-height: 20px; }"
            "QComboBox:hover, QComboBox:focus { border-color: #7C5CFF; }"
            "QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right; "
            "width: 26px; border-left: 1px solid #2A2F3D; border-top-right-radius: 8px; border-bottom-right-radius: 8px; }"
            "QComboBox::down-arrow { width: 0px; height: 0px; border-left: 5px solid transparent; "
            "border-right: 5px solid transparent; border-top: 6px solid #c9d1d9; }"
            "QComboBox QAbstractItemView { background-color: #161922; border: 1px solid #2A2F3D; "
            "selection-background-color: #2A2F3D; color: #f0f6fc; padding: 4px; }"
        )
        sec_btn_style = (
            "QPushButton { background-color: #1E222E; border: 1px solid #2A2F3D; border-radius: 8px; "
            "padding: 7px 14px; color: #e6edf3; font-weight: 600; font-size: 12px; }"
            "QPushButton:hover { background-color: #2A2F3D; border-color: #7C5CFF; color: #ffffff; }"
            "QPushButton:disabled { background-color: #141720; border-color: #222633; color: #565e6d; }"
        )
        primary_btn_style = (
            "QPushButton { background-color: #7C5CFF; border: 1px solid #967DFF; border-radius: 8px; "
            "padding: 10px 18px; color: #ffffff; font-weight: 700; font-size: 14px; }"
            "QPushButton:hover { background-color: #8D70FF; border-color: #B09EFF; }"
            "QPushButton:pressed { background-color: #6545E5; }"
            "QPushButton:disabled { background-color: #2A2F3D; border-color: #363C4E; color: #8b949e; }"
        )

        # Left Card: 30s Calibration Script
        script_card = QFrame()
        script_card.setObjectName("clone-card")
        script_card.setStyleSheet(card_style)
        s_layout = QVBoxLayout(script_card)
        s_layout.setContentsMargins(16, 16, 16, 16)
        s_layout.setSpacing(10)

        s_hdr = QHBoxLayout()
        lbl_s = QLabel("1. Read Aloud (~30s Calibration Script)")
        lbl_s.setProperty("class", "heading-2")
        self.btn_copy_script = QPushButton("📋 Copy Script")
        self.btn_copy_script.setStyleSheet(sec_btn_style)
        self.btn_copy_script.setCursor(Qt.CursorShape.PointingHandCursor)
        s_hdr.addWidget(lbl_s)
        s_hdr.addStretch()
        s_hdr.addWidget(self.btn_copy_script)
        s_layout.addLayout(s_hdr)

        lbl_tip = QLabel("Record in a quiet room at a natural conversational pace. Covers statements, a question, pauses, and tech terms.")
        lbl_tip.setProperty("class", "muted")
        lbl_tip.setWordWrap(True)
        s_layout.addWidget(lbl_tip)

        self.txt_calibration = QPlainTextEdit()
        self.txt_calibration.setPlainText(CALIBRATION_SCRIPT)
        self.txt_calibration.setReadOnly(True)
        self.txt_calibration.setMinimumHeight(155)
        self.txt_calibration.setStyleSheet("font-size: 14px; line-height: 1.5; background-color: #11131A; border: 1px solid #2A2F3D; border-radius: 8px; padding: 12px; color: #e6edf3;")
        s_layout.addWidget(self.txt_calibration)
        top_row.addWidget(script_card, 1)

        # Right Card: Upload & Create Character
        form_card = QFrame()
        form_card.setObjectName("clone-card")
        form_card.setStyleSheet(card_style)
        f_layout = QVBoxLayout(form_card)
        f_layout.setContentsMargins(16, 16, 16, 16)
        f_layout.setSpacing(10)

        lbl_f = QLabel("2. Upload Recording & Create Character")
        lbl_f.setProperty("class", "heading-2")
        f_layout.addWidget(lbl_f)

        file_row = QHBoxLayout()
        file_row.setSpacing(8)
        self.edit_audio_path = QLineEdit()
        self.edit_audio_path.setPlaceholderText("Select .wav or .mp3 recording (20–45 sec)...")
        self.edit_audio_path.setReadOnly(True)
        self.edit_audio_path.setStyleSheet(input_style)
        self.btn_browse = QPushButton("📂 Browse...")
        self.btn_browse.setStyleSheet(sec_btn_style)
        self.btn_browse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_play_sample = QPushButton("▶ Play")
        self.btn_play_sample.setStyleSheet(sec_btn_style)
        self.btn_play_sample.setEnabled(False)
        self.btn_play_sample.setCursor(Qt.CursorShape.PointingHandCursor)
        file_row.addWidget(self.edit_audio_path, 1)
        file_row.addWidget(self.btn_browse)
        file_row.addWidget(self.btn_play_sample)
        f_layout.addLayout(file_row)

        f_layout.addWidget(QLabel("Custom Character Name:"))
        self.edit_char_name = QLineEdit()
        self.edit_char_name.setPlaceholderText("e.g., abhi_studio or vyrox_host")
        self.edit_char_name.setStyleSheet(input_style)
        f_layout.addWidget(self.edit_char_name)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(10)
        lang_col = QVBoxLayout()
        lang_col.addWidget(QLabel("Language:"))
        self.combo_lang = QComboBox()
        self.combo_lang.addItem("English (en)", "en")
        self.combo_lang.addItem("Kannada (kn)", "kn")
        self.combo_lang.setStyleSheet(combo_style)
        lang_col.addWidget(self.combo_lang)

        gender_col = QVBoxLayout()
        gender_col.addWidget(QLabel("Voice Gender:"))
        self.combo_gender = QComboBox()
        self.combo_gender.addItems(["Male", "Female"])
        self.combo_gender.setStyleSheet(combo_style)
        gender_col.addWidget(self.combo_gender)

        meta_row.addLayout(lang_col, 1)
        meta_row.addLayout(gender_col, 1)
        f_layout.addLayout(meta_row)

        f_layout.addStretch()

        self.btn_create = QPushButton("🧬 Create Cloned Voice")
        self.btn_create.setStyleSheet(primary_btn_style)
        self.btn_create.setFixedHeight(42)
        self.btn_create.setCursor(Qt.CursorShape.PointingHandCursor)
        f_layout.addWidget(self.btn_create)
        top_row.addWidget(form_card, 1)

        main_layout.addLayout(top_row)

        # Saved Cloned Voices Section
        saved_card = QFrame()
        saved_card.setObjectName("clone-card")
        saved_card.setStyleSheet(card_style)
        saved_layout = QVBoxLayout(saved_card)
        saved_layout.setContentsMargins(16, 16, 16, 16)
        saved_layout.setSpacing(10)

        lbl_saved = QLabel("3. Saved Cloned Characters")
        lbl_saved.setProperty("class", "heading-2")
        saved_layout.addWidget(lbl_saved)

        self.saved_list_layout = QVBoxLayout()
        self.saved_list_layout.setSpacing(8)
        saved_layout.addLayout(self.saved_list_layout)
        main_layout.addWidget(saved_card)
        main_layout.addStretch()

        scroll.setWidget(container)
        root.addWidget(scroll)

    def _connect_signals(self):
        self.btn_copy_script.clicked.connect(self._copy_script)
        self.btn_browse.clicked.connect(self._browse_audio)
        self.btn_play_sample.clicked.connect(self._play_selected_sample)
        self.btn_create.clicked.connect(self._create_voice)
        self.btn_download_weights.clicked.connect(self._download_converter)

    def refresh(self):
        ready = self.cloner.is_converter_ready()
        if ready:
            self.lbl_engine_status.setText("OpenVoice V2 Ready")
            self.lbl_engine_status.setProperty("class", "badge-success")
            self.lbl_engine_status.setStyleSheet("background-color: #1f3b2b; border: 1px solid #238636; border-radius: 4px; padding: 4px 10px; color: #3fb950; font-size: 11px; font-weight: 700;")
            self.btn_download_weights.setVisible(False)
        else:
            self.lbl_engine_status.setText("OpenVoice V2 Weights Missing")
            self.lbl_engine_status.setStyleSheet("background-color: rgba(210, 153, 34, 0.2); border: 1px solid #d29922; border-radius: 4px; padding: 4px 10px; color: #d29922; font-size: 11px; font-weight: 700;")
            self.btn_download_weights.setVisible(True)

        self._refresh_saved_list()

    def _refresh_saved_list(self):
        while self.saved_list_layout.count():
            item = self.saved_list_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        custom_voices = self.voice_manager.load_custom_voices()
        if not custom_voices:
            empty = QLabel("No cloned characters yet. Upload a 30s recording above to create your first custom voice.")
            empty.setProperty("class", "muted")
            self.saved_list_layout.addWidget(empty)
            return

        for v_id, meta in custom_voices.items():
            row_frame = QFrame()
            row_frame.setStyleSheet("background-color: #0d1117; border: 1px solid #30363d; border-radius: 8px; padding: 8px;")
            row = QHBoxLayout(row_frame)
            row.setContentsMargins(10, 6, 10, 6)

            info_lbl = QLabel(
                f"<b>{meta['name']}</b>  <span style='color:#8b949e;'>({meta['id']} • {meta['language']} • {meta['gender']} • {meta.get('source_duration_sec', '?')}s)</span>"
            )
            row.addWidget(info_lbl, 1)

            btn_prev = QPushButton("▶ Preview")
            btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_prev.clicked.connect(lambda checked=False, vid=v_id: self._preview_cloned_voice(vid))

            btn_use = QPushButton("⚡ Use in Studio")
            btn_use.setProperty("class", "btn-primary")
            btn_use.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_use.clicked.connect(lambda checked=False, vid=v_id: self.voice_selected_for_studio.emit(vid))

            btn_del = QPushButton("🗑 Delete")
            btn_del.setProperty("class", "btn-danger")
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.clicked.connect(lambda checked=False, vid=v_id, nm=meta['name']: self._delete_voice(vid, nm))

            row.addWidget(btn_prev)
            row.addWidget(btn_use)
            row.addWidget(btn_del)
            self.saved_list_layout.addWidget(row_frame)

    def _copy_script(self):
        QApplication.clipboard().setText(CALIBRATION_SCRIPT)
        self.status_message_requested.emit("Calibration script copied to clipboard.", "info")

    def _browse_audio(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Calibration Audio", "", "Audio Files (*.wav *.mp3)"
        )
        if path:
            self._selected_audio_path = path
            self.edit_audio_path.setText(path)
            self.btn_play_sample.setEnabled(True)

    def _play_selected_sample(self):
        if self._selected_audio_path and os.path.exists(self._selected_audio_path):
            self.player.load_audio(self._selected_audio_path)
            self.player.play()

    def _download_converter(self):
        self.btn_download_weights.setEnabled(False)
        self.dl_progress.setVisible(True)
        self.dl_progress.setValue(0)
        self._dl_worker = _DownloadConverterWorker(self.cloner)
        self._dl_worker.progress.connect(lambda pct, msg: (self.dl_progress.setValue(pct), self.status_message_requested.emit(msg, "info")))
        self._dl_worker.finished_ok.connect(self._on_download_done)
        self._dl_worker.failed.connect(self._on_download_failed)
        self._dl_worker.start()

    def _on_download_done(self):
        self.btn_download_weights.setEnabled(True)
        self.dl_progress.setVisible(False)
        self.refresh()
        self.status_message_requested.emit("OpenVoice V2 converter downloaded and ready!", "success")

    def _on_download_failed(self, err: str):
        self.btn_download_weights.setEnabled(True)
        self.dl_progress.setVisible(False)
        self.status_message_requested.emit(f"Download failed: {err}", "error")

    def _create_voice(self):
        name = self.edit_char_name.text().strip()
        if not name:
            self.status_message_requested.emit("Please enter a Custom Character Name.", "error")
            return
        if not self._selected_audio_path:
            self.status_message_requested.emit("Please select a .wav or .mp3 recording first.", "error")
            return
        if not self.cloner.is_converter_ready():
            self.status_message_requested.emit("Please download OpenVoice V2 weights first.", "error")
            return

        self.btn_create.setEnabled(False)
        self.btn_create.setText("Analyzing pitch & building speaker profile...")
        self.status_message_requested.emit("Analyzing pitch & building speaker profile...", "info")
        lang = self.combo_lang.currentData() or "en"
        gender = self.combo_gender.currentText()

        self._clone_worker = _CloneWorker(self.cloner, self.engine, name, self._selected_audio_path, lang, gender)
        self._clone_worker.finished_meta.connect(self._on_clone_done)
        self._clone_worker.failed.connect(self._on_clone_failed)
        self._clone_worker.start()

    def _on_clone_done(self, meta: dict):
        self.btn_create.setEnabled(True)
        self.btn_create.setText("🧬 Create Cloned Voice")
        self.edit_char_name.clear()
        self.refresh()
        self.status_message_requested.emit(f"Cloned voice created ({meta['name']}).", "success")
        self.voice_created.emit(meta["id"])

    def _on_clone_failed(self, err: str):
        self.btn_create.setEnabled(True)
        self.btn_create.setText("🧬 Create Cloned Voice")
        self.status_message_requested.emit(f"Voice clone failed: {err}", "error")

    def _preview_cloned_voice(self, voice_id: str):
        info = self.voice_manager.get_voice_info(voice_id)
        is_kn = (info.get("language_code") == "kn")
        preview_text = (
            "ನಮಸ್ಕಾರ! ಇದು ನನ್ನ ಕ್ಲೋನ್ ಮಾಡಿದ ಧ್ವನಿ."
            if is_kn
            else f"Hey there! This is {info.get('name', 'my cloned voice')} speaking in VYROX Voice Studio."
        )
        temp_dir = self.config.get_path("temp_dir")
        self.status_message_requested.emit(f"Generating cloned preview for {info.get('name', voice_id)}...", "info")

        def on_done(res):
            audio = res.get("audio")
            sr = res.get("sample_rate", 24000)
            if audio is not None and len(audio) > 0:
                p = os.path.abspath(os.path.join(temp_dir, f"preview_{voice_id}.wav"))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                sf.write(p, audio, sr)
                self.player.load_audio(p)
                self.player.play()
                self.status_message_requested.emit(f"Playing preview for {info.get('name', voice_id)}.", "success")

        self._preview_worker = SpeechGenerationWorker(
            engine=self.engine,
            script=preview_text,
            voice=voice_id,
            speed=1.0,
            model_name="kokoro-v1.0.onnx",
            language="kn" if is_kn else "en",
            temp_dir=temp_dir,
        )
        self._preview_worker.generation_finished.connect(on_done)
        self._preview_worker.generation_failed.connect(lambda err: self.status_message_requested.emit(f"Preview error: {err}", "error"))
        self._preview_worker.start()

    def _delete_voice(self, voice_id: str, name: str):
        reply = QMessageBox.question(
            self, "Delete Cloned Voice",
            f"Delete cloned character '{name}' ({voice_id})?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.cloner.delete_custom_voice(voice_id)
            self.refresh()
            self.voice_deleted.emit(voice_id)
            self.status_message_requested.emit(f"Deleted cloned voice '{name}'.", "info")
