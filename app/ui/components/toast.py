"""
Floating Toast Notification Widget for VYROX Voice Studio.
"""
from PySide6.QtWidgets import QWidget, QLabel, QHBoxLayout, QGraphicsOpacityEffect
from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve

class ToastNotification(QWidget):
    """Floating non-intrusive toast notification banner."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.SubWindow | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)

        self.lbl_icon = QLabel("ℹ️")
        self.lbl_msg = QLabel("")
        self.lbl_msg.setStyleSheet("color: #ffffff; font-weight: 500; font-size: 13px;")

        layout.addWidget(self.lbl_icon)
        layout.addWidget(self.lbl_msg)

        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self._fade_out)

        self.hide()

    def show_message(self, message: str, level: str = "info", duration_ms: int = 3500):
        """Displays toast message with styling according to level (success, warning, error, info)."""
        icons = {
            "success": "✅",
            "warning": "⚠️",
            "error": "❌",
            "info": "ℹ️"
        }
        bg_colors = {
            "success": "rgba(35, 134, 54, 0.95)",
            "warning": "rgba(187, 128, 9, 0.95)",
            "error": "rgba(218, 54, 51, 0.95)",
            "info": "rgba(33, 38, 45, 0.95)"
        }
        border_colors = {
            "success": "#3fb950",
            "warning": "#d29922",
            "error": "#f85149",
            "info": "#58a6ff"
        }

        self.lbl_icon.setText(icons.get(level, "ℹ️"))
        self.lbl_msg.setText(message)
        
        bg = bg_colors.get(level, bg_colors["info"])
        border = border_colors.get(level, border_colors["info"])
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
        """)

        self.adjustSize()
        if self.parent():
            parent_rect = self.parent().rect()
            x = parent_rect.width() - self.width() - 24
            y = parent_rect.height() - self.height() - 96
            self.move(x, y)

        self.opacity_effect.setOpacity(1.0)
        self.show()
        self.raise_()
        self.hide_timer.start(duration_ms)

    def _fade_out(self):
        self.anim = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.anim.setDuration(400)
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.finished.connect(self.hide)
        self.anim.start()
