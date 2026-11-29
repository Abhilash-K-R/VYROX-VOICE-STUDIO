"""
Dashboard View for VYROX Voice Studio.
Displays overview metrics, recent projects, quick creation flow, and offline readiness status.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame, QTableWidget,
    QTableWidgetItem, QHeaderView, QScrollArea
)
from PySide6.QtCore import Signal, Qt
from app.projects.project_manager import ProjectManager
from app.database.repository import Repository
from app.utils.file_utils import format_duration

class DashboardView(QWidget):
    """Main application dashboard view."""

    create_project_clicked = Signal()
    open_studio_clicked = Signal(str)  # project_id
    browse_voices_clicked = Signal()
    view_audio_clicked = Signal()

    def __init__(self, project_manager: ProjectManager, repository: Repository, parent=None):
        super().__init__(parent)
        self.project_manager = project_manager
        self.repository = repository
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 28, 32, 28)
        main_layout.setSpacing(24)

        # Header Section
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        
        lbl_title = QLabel("Dashboard")
        lbl_title.setProperty("class", "heading-1")
        lbl_subtitle = QLabel("Create and manage local AI voiceovers for your YouTube videos.")
        lbl_subtitle.setProperty("class", "muted")
        
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # Quick New Project Button
        btn_new_proj = QPushButton("+ New Project")
        btn_new_proj.setProperty("class", "btn-primary")
        btn_new_proj.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_new_proj.clicked.connect(self.create_project_clicked.emit)
        header_layout.addWidget(btn_new_proj)

        main_layout.addLayout(header_layout)

        # Stats Cards Grid Row
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(16)

        self.card_projects = self._create_stat_card("Total Projects", "0", "📁", "#a371f7")
        self.card_audio = self._create_stat_card("Audio Generated", "0 tracks", "🎵", "#388bfd")
        self.card_voice = self._create_stat_card("Active AI Voice", "Bella (US)", "🎙️", "#2ea043")
        self.card_offline = self._create_stat_card("Offline Engine", "100% Ready", "🛡️", "#3fb950")

        stats_layout.addWidget(self.card_projects)
        stats_layout.addWidget(self.card_audio)
        stats_layout.addWidget(self.card_voice)
        stats_layout.addWidget(self.card_offline)
        main_layout.addLayout(stats_layout)

        # Recent Projects Section
        recent_box = QVBoxLayout()
        recent_box.setSpacing(12)

        recent_header = QHBoxLayout()
        lbl_recent = QLabel("Recent Projects")
        lbl_recent.setProperty("class", "heading-2")
        recent_header.addWidget(lbl_recent)
        recent_header.addStretch()

        btn_all_projects = QPushButton("View All Projects")
        btn_all_projects.setProperty("class", "btn-secondary")
        btn_all_projects.setCursor(Qt.CursorShape.PointingHandCursor)
        recent_header.addWidget(btn_all_projects)
        recent_box.addLayout(recent_header)

        # Table of Recent Projects
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Project Name", "Voice", "Words", "Updated", "Action"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setShowGrid(False)

        recent_box.addWidget(self.table)
        main_layout.addLayout(recent_box)

        # Connect
        btn_all_projects.clicked.connect(lambda: self.open_studio_clicked.emit(""))

    def _create_stat_card(self, title: str, value: str, icon: str, color_hex: str) -> QFrame:
        card = QFrame()
        card.setProperty("class", "card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(6)

        hdr = QHBoxLayout()
        lbl_icon = QLabel(icon)
        lbl_icon.setStyleSheet("font-size: 18px;")
        lbl_title = QLabel(title)
        lbl_title.setProperty("class", "muted")
        hdr.addWidget(lbl_icon)
        hdr.addWidget(lbl_title)
        hdr.addStretch()
        layout.addLayout(hdr)

        lbl_val = QLabel(value)
        lbl_val.setStyleSheet(f"font-size: 22px; font-weight: 700; color: {color_hex};")
        lbl_val.setObjectName(f"val_{title.lower().replace(' ', '_')}")
        layout.addWidget(lbl_val)

        return card

    def refresh(self):
        """Reloads stats and recent projects list from SQLite."""
        projects = self.project_manager.list_recent_projects(limit=10)
        audio_records = self.repository.list_audio_records(limit=100)

        # Update Stat Cards
        val_proj = self.card_projects.findChild(QLabel, "val_total_projects")
        if val_proj:
            val_proj.setText(str(len(self.project_manager.list_recent_projects(limit=1000))))

        val_aud = self.card_audio.findChild(QLabel, "val_audio_generated")
        if val_aud:
            val_aud.setText(f"{len(audio_records)} tracks")

        # Populate Table
        self.table.setRowCount(0)
        for row_idx, p in enumerate(projects):
            self.table.insertRow(row_idx)

            item_name = QTableWidgetItem(p.name)
            item_name.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)

            item_voice = QTableWidgetItem(p.voice)
            item_voice.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            item_words = QTableWidgetItem(str(p.word_count))
            item_words.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # Updated date
            date_str = p.updated_at.split("T")[0] if "T" in p.updated_at else p.updated_at
            item_date = QTableWidgetItem(date_str)
            item_date.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # Action button
            btn_open = QPushButton("Open in Studio")
            btn_open.setProperty("class", "btn-secondary")
            btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_open.clicked.connect(lambda _, pid=p.id: self.open_studio_clicked.emit(pid))

            self.table.setItem(row_idx, 0, item_name)
            self.table.setItem(row_idx, 1, item_voice)
            self.table.setItem(row_idx, 2, item_words)
            self.table.setItem(row_idx, 3, item_date)
            self.table.setCellWidget(row_idx, 4, btn_open)
