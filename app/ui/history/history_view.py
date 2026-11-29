"""
Project History View for VYROX Voice Studio.
Displays, searches, renames, and manages YouTube video script projects.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, QMessageBox,
    QInputDialog
)
from PySide6.QtCore import Signal, Qt
from app.projects.project_manager import ProjectManager
from app.utils.file_utils import format_duration

class HistoryView(QWidget):
    """View to manage all saved projects."""

    open_project_in_studio = Signal(str)  # project_id
    status_message_requested = Signal(str, str)

    def __init__(self, project_manager: ProjectManager, parent=None):
        super().__init__(parent)
        self.project_manager = project_manager
        self._all_projects = []

        self._init_ui()
        self.refresh()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(20)

        # Header Toolbar
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        lbl_title = QLabel("Project History")
        lbl_title.setProperty("class", "heading-1")
        lbl_subtitle = QLabel("Manage your YouTube script projects and voiceover sessions.")
        lbl_subtitle.setProperty("class", "muted")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("🔍 Search projects...")
        self.edit_search.setFixedWidth(240)
        self.edit_search.textChanged.connect(self._apply_search)
        header_layout.addWidget(self.edit_search)

        btn_refresh = QPushButton("🔄 Refresh")
        btn_refresh.setProperty("class", "btn-secondary")
        btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_refresh.clicked.connect(self.refresh)
        header_layout.addWidget(btn_refresh)

        main_layout.addLayout(header_layout)

        # Projects Table
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Project Name", "Voice", "Words", "Status", "Last Modified", "Actions"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setShowGrid(False)

        main_layout.addWidget(self.table)

    def refresh(self):
        """Reloads projects from repository."""
        self._all_projects = self.project_manager.list_recent_projects(limit=500)
        self._apply_search()

    def _apply_search(self):
        query = self.edit_search.text().lower().strip()
        filtered = [
            p for p in self._all_projects
            if not query or query in p.name.lower() or query in p.voice.lower()
        ]

        self.table.setRowCount(0)
        for row_idx, p in enumerate(filtered):
            self.table.insertRow(row_idx)

            item_name = QTableWidgetItem(p.name)
            item_name.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)

            item_voice = QTableWidgetItem(p.voice)
            item_voice.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            item_words = QTableWidgetItem(str(p.word_count))
            item_words.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            item_status = QTableWidgetItem(p.status.capitalize())
            item_status.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            date_str = p.updated_at.split("T")[0] if "T" in p.updated_at else p.updated_at
            item_date = QTableWidgetItem(date_str)
            item_date.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # Actions Cell
            actions_widget = QWidget()
            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(4, 2, 4, 2)
            actions_layout.setSpacing(6)

            btn_open = QPushButton("Open in Studio")
            btn_open.setProperty("class", "btn-secondary")
            btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_open.clicked.connect(lambda _, pid=p.id: self.open_project_in_studio.emit(pid))

            btn_rename = QPushButton("✏️")
            btn_rename.setToolTip("Rename Project")
            btn_rename.setFixedSize(30, 28)
            btn_rename.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_rename.clicked.connect(lambda _, pid=p.id, cur=p.name: self._rename_project(pid, cur))

            btn_delete = QPushButton("🗑️")
            btn_delete.setToolTip("Delete Project")
            btn_delete.setFixedSize(30, 28)
            btn_delete.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_delete.clicked.connect(lambda _, pid=p.id, name=p.name: self._delete_project(pid, name))

            actions_layout.addWidget(btn_open)
            actions_layout.addWidget(btn_rename)
            actions_layout.addWidget(btn_delete)

            self.table.setItem(row_idx, 0, item_name)
            self.table.setItem(row_idx, 1, item_voice)
            self.table.setItem(row_idx, 2, item_words)
            self.table.setItem(row_idx, 3, item_status)
            self.table.setItem(row_idx, 4, item_date)
            self.table.setCellWidget(row_idx, 5, actions_widget)

    def _rename_project(self, project_id: str, current_name: str):
        new_name, ok = QInputDialog.getText(self, "Rename Project", "Enter new project name:", text=current_name)
        if ok and new_name.strip():
            self.project_manager.rename_project(project_id, new_name.strip())
            self.refresh()
            self.status_message_requested.emit(f"Project renamed to '{new_name.strip()}'.", "success")

    def _delete_project(self, project_id: str, name: str):
        reply = QMessageBox.question(
            self, "Delete Project",
            f"Are you sure you want to delete project '{name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.project_manager.delete_project(project_id)
            self.refresh()
            self.status_message_requested.emit(f"Project '{name}' deleted.", "info")
