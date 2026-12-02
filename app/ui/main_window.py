"""
Main Window for VYROX Voice Studio.
Orchestrates sidebar navigation, screen switching, global audio player dock,
auto-saving, and unified toast notifications.
"""
import os
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget,
    QMessageBox, QInputDialog, QApplication
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon

from app.core.configuration import Configuration
from app.database.database_manager import DatabaseManager
from app.database.repository import Repository
from app.projects.project_manager import ProjectManager
from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.engine import TTSEngine
from app.audio.player import AudioPlayer

from app.ui.styles import DARK_THEME_QSS
from app.ui.components.sidebar import Sidebar
from app.ui.components.player_widget import PlayerWidget
from app.ui.components.toast import ToastNotification
from app.ui.dashboard.dashboard_view import DashboardView
from app.ui.studio.studio_view import StudioView
from app.ui.voice_library.voice_library_view import VoiceLibraryView
from app.ui.voice_clone.voice_clone_view import VoiceCloneView
from app.ui.audio_library.audio_library_view import AudioLibraryView
from app.ui.history.history_view import HistoryView
from app.ui.settings.settings_view import SettingsView

class MainWindow(QMainWindow):
    """Main desktop application window for VYROX Voice Studio."""

    def __init__(self, config: Configuration):
        super().__init__()
        self.config = config
        
        # Initialize Backend Subsystems
        db_path = self.config.get_path("database_file")
        self.db_manager = DatabaseManager(db_path)
        self.repository = Repository(self.db_manager)
        
        proj_dir = self.config.get_path("projects_dir")
        self.project_manager = ProjectManager(self.repository, proj_dir)
        
        models_dir = self.config.get_path("models_dir")
        self.model_manager = ModelManager(models_dir)
        
        voices_dir = self.config.get_path("voices_dir")
        self.voice_manager = VoiceManager(voices_dir)
        
        self.tts_engine = TTSEngine(self.model_manager, self.voice_manager)
        self.audio_player = AudioPlayer(self)

        # Ensure default project exists
        self.project_manager.create_project(name="YouTube Video 1")

        self._init_window()
        self._init_ui()
        self._connect_signals()
        self._start_autosave_timer()

    def _init_window(self):
        self.setWindowTitle("VYROX Voice Studio — Offline AI Text-to-Speech")
        self.resize(1240, 780)
        self.setMinimumSize(1080, 680)
        self.setStyleSheet(DARK_THEME_QSS)

    def _init_ui(self):
        # Central widget with horizontal split (Sidebar + Main Area)
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)
        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Sidebar
        self.sidebar = Sidebar(self)
        root_layout.addWidget(self.sidebar)

        # 2. Main content area (Views stacked on top of docked audio player)
        content_area = QWidget()
        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Stacked Screens
        self.stack = QStackedWidget()
        
        self.view_dashboard = DashboardView(self.project_manager, self.repository, self)
        self.view_studio = StudioView(
            self.tts_engine,
            self.voice_manager,
            self.model_manager,
            self.project_manager,
            self.audio_player,
            self
        )
        self.view_voices = VoiceLibraryView(self.voice_manager, self.tts_engine, self.audio_player, self)
        self.view_audio = AudioLibraryView(self.repository, self.audio_player, self)
        self.view_history = HistoryView(self.project_manager, self)
        self.view_settings = SettingsView(self.config, self.model_manager, self.voice_manager, self)
        self.view_voice_clone = VoiceCloneView(self.config, self.voice_manager, self.tts_engine, self.audio_player, self)

        self.stack.addWidget(self.view_dashboard)   # Index 0
        self.stack.addWidget(self.view_studio)      # Index 1
        self.stack.addWidget(self.view_voices)      # Index 2
        self.stack.addWidget(self.view_audio)       # Index 3
        self.stack.addWidget(self.view_history)     # Index 4
        self.stack.addWidget(self.view_settings)    # Index 5
        self.stack.addWidget(self.view_voice_clone) # Index 6

        content_layout.addWidget(self.stack, 1)

        # Docked Bottom Player Bar
        self.player_widget = PlayerWidget(self.audio_player, self)
        content_layout.addWidget(self.player_widget, 0)

        root_layout.addWidget(content_area, 1)

        # Floating Toast Notification
        self.toast = ToastNotification(self)

    def _connect_signals(self):
        # Sidebar tab change
        self.sidebar.tab_changed.connect(self._switch_screen)

        # Dashboard navigation
        self.view_dashboard.create_project_clicked.connect(self._create_new_project)
        self.view_dashboard.open_studio_clicked.connect(self._open_project_in_studio)

        # Voice Library navigation
        self.view_voices.voice_selected_for_studio.connect(self._on_voice_selected_from_library)

        # Voice Clone navigation & global sync
        self.view_voice_clone.voice_created.connect(lambda _vid: self._sync_custom_voices())
        self.view_voice_clone.voice_deleted.connect(lambda _vid: self._sync_custom_voices())
        self.view_voice_clone.voice_selected_for_studio.connect(self._on_voice_selected_from_library)

        # History View navigation
        self.view_history.open_project_in_studio.connect(self._open_project_in_studio)

        # Player Widget Exports
        self.player_widget.export_wav_requested.connect(lambda: self.view_studio.export_audio("wav"))
        self.player_widget.export_mp3_requested.connect(lambda: self.view_studio.export_audio("mp3"))

        # Toast notifications from all views
        self.audio_player.error_occurred.connect(lambda err: self.toast.show_message(err, "error"))
        self.view_studio.status_message_requested.connect(self.toast.show_message)
        self.view_voices.status_message_requested.connect(self.toast.show_message)
        self.view_audio.status_message_requested.connect(self.toast.show_message)
        self.view_history.status_message_requested.connect(self.toast.show_message)
        self.view_settings.status_message_requested.connect(self.toast.show_message)
        self.view_voice_clone.status_message_requested.connect(self.toast.show_message)

    def _switch_screen(self, index: int):
        self.stack.setCurrentIndex(index)
        self.sidebar.set_active_tab(index)
        
        # Trigger data refresh on navigation
        if index == 0:
            self.view_dashboard.refresh()
        elif index == 2:
            self.view_voices.refresh()
        elif index == 3:
            self.view_audio.refresh()
        elif index == 4:
            self.view_history.refresh()
        elif index == 6:
            self.view_voice_clone.refresh()

    def _sync_custom_voices(self):
        """Refreshes Voice Library and Voice Studio dropdowns after cloning or deleting a voice."""
        self.view_voices.refresh()
        self.view_studio._set_language(self.view_studio._current_language)

    def _create_new_project(self):
        name, ok = QInputDialog.getText(self, "New Project", "Enter Project Name:", text="YouTube Video Script")
        if ok and name.strip():
            proj = self.project_manager.create_project(name=name.strip())
            self.sidebar.set_active_project_name(proj.name)
            self.view_studio.load_project(proj.id)
            self._switch_screen(1)
            self.toast.show_message(f"Created new project: {proj.name}", "success")

    def _open_project_in_studio(self, project_id: str):
        if not project_id:
            # Open default or current project
            self._switch_screen(1)
            return

        self.view_studio.load_project(project_id)
        if self.project_manager.active_project:
            self.sidebar.set_active_project_name(self.project_manager.active_project.name)
        self._switch_screen(1)

    def _on_voice_selected_from_library(self, voice_id: str):
        self.view_studio.set_voice(voice_id)
        self._switch_screen(1)
        self.toast.show_message(f"Switched voice to {voice_id}", "success")

    def _start_autosave_timer(self):
        interval_sec = self.config.get("application.auto_save_interval_sec", 30)
        self.autosave_timer = QTimer(self)
        self.autosave_timer.setInterval(interval_sec * 1000)
        self.autosave_timer.timeout.connect(self._autosave)
        self.autosave_timer.start()

    def _autosave(self):
        # Only autosave if in studio view and active project exists
        if self.stack.currentIndex() == 1 and self.project_manager.active_project:
            script = self.view_studio.text_editor.toPlainText()
            if script:
                self.project_manager.save_current_project(script=script)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Keep toast in correct position
        if hasattr(self, "toast") and self.toast.isVisible():
            parent_rect = self.rect()
            x = parent_rect.width() - self.toast.width() - 24
            y = parent_rect.height() - self.toast.height() - 96
            self.toast.move(x, y)
