"""
Modern Creator Studio Navigation Sidebar.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame, QButtonGroup, QSpacerItem, QSizePolicy
)
from PySide6.QtCore import Signal, Qt

class Sidebar(QFrame):
    """Sidebar navigation panel for VYROX Voice Studio."""

    # Navigation signal emitting tab index (0=Dashboard, 1=Studio, 2=Voices, 3=Audio, 4=History, 5=Settings)
    tab_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(240)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 20, 16, 20)
        layout.setSpacing(8)

        # App Brand Header
        brand_layout = QVBoxLayout()
        brand_layout.setSpacing(4)
        
        title = QLabel("VYROX")
        title.setStyleSheet("font-size: 20px; font-weight: 800; color: #f0f6fc; letter-spacing: 1px;")
        subtitle = QLabel("VOICE STUDIO")
        subtitle.setStyleSheet("font-size: 11px; font-weight: 700; color: #a371f7; letter-spacing: 2px;")
        
        brand_layout.addWidget(title)
        brand_layout.addWidget(subtitle)
        
        badge_layout = QHBoxLayout()
        badge = QLabel("OFFLINE AI ENGINE")
        badge.setStyleSheet("background-color: #1f3b2b; color: #3fb950; font-size: 9px; font-weight: 700; padding: 2px 6px; border-radius: 4px; border: 1px solid #238636;")
        badge_layout.addWidget(badge)
        badge_layout.addStretch()
        brand_layout.addLayout(badge_layout)
        
        layout.addLayout(brand_layout)
        layout.addSpacing(20)

        # Navigation Buttons Group
        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)

        nav_items = [
            (0, "Dashboard", "📊"),
            (1, "Voice Studio", "🎙️"),
            (2, "Voice Library", "👥"),
            (6, "Voice Clone", "🧬"),
            (3, "Audio Library", "🎵"),
            (4, "Project History", "📁"),
            (5, "Settings", "⚙️")
        ]

        self.buttons = {}
        for index, label, icon in nav_items:
            btn = QPushButton(f"{icon}  {label}")
            btn.setProperty("class", "nav-btn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_group.addButton(btn, index)
            layout.addWidget(btn)
            self.buttons[index] = btn

        self.btn_group.idClicked.connect(self._on_btn_clicked)
        self.buttons[0].setChecked(True)

        layout.addStretch()

        # Active Project Indicator Card
        self.project_card = QFrame()
        self.project_card.setStyleSheet("background-color: #0d1117; border: 1px solid #30363d; border-radius: 6px; padding: 10px;")
        proj_layout = QVBoxLayout(self.project_card)
        proj_layout.setContentsMargins(6, 6, 6, 6)
        proj_layout.setSpacing(2)
        
        p_hdr = QLabel("ACTIVE PROJECT")
        p_hdr.setStyleSheet("font-size: 9px; font-weight: 700; color: #8b949e; letter-spacing: 1px;")
        self.lbl_active_project = QLabel("Untitled Project")
        self.lbl_active_project.setStyleSheet("font-size: 12px; font-weight: 600; color: #f0f6fc;")
        self.lbl_active_project.setWordWrap(True)
        
        proj_layout.addWidget(p_hdr)
        proj_layout.addWidget(self.lbl_active_project)
        layout.addWidget(self.project_card)

        # Hardware & Offline status badge
        hw_label = QLabel("Intel CPU • 16GB RAM • Local")
        hw_label.setStyleSheet("font-size: 10px; color: #8b949e; margin-top: 4px;")
        layout.addWidget(hw_label)

    def _on_btn_clicked(self, tab_id: int):
        self.tab_changed.emit(tab_id)

    def set_active_tab(self, index: int):
        if index in self.buttons:
            self.buttons[index].setChecked(True)

    def set_active_project_name(self, name: str):
        self.lbl_active_project.setText(name)
