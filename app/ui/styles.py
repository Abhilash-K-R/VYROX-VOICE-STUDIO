"""
Dark Creator-Studio Stylesheet & Design Tokens for VYROX Voice Studio.
Crafted for modern Windows 11 desktop feel with obsidian palette, violet accents,
sleek borders, and refined typography.
"""

DARK_THEME_QSS = """
/* Global Window & Fonts */
QWidget {
    background-color: #0d1117;
    color: #e6edf3;
    font-family: "Segoe UI", "Inter", -apple-system, sans-serif;
    font-size: 13px;
    selection-background-color: #8957e5;
    selection-color: #ffffff;
}

/* Scrollbars */
QScrollBar:vertical {
    border: none;
    background: #161b22;
    width: 8px;
    border-radius: 4px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #30363d;
    min-height: 20px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #484f58;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background: #161b22;
    height: 8px;
    border-radius: 4px;
    margin: 0px;
}
QScrollBar::handle:horizontal {
    background: #30363d;
    min-width: 20px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover {
    background: #484f58;
}

/* Sidebar */
QFrame#sidebar {
    background-color: #161b22;
    border-right: 1px solid #21262d;
}

QPushButton.nav-btn {
    text-align: left;
    padding: 10px 16px;
    border: none;
    border-radius: 8px;
    background-color: transparent;
    color: #8b949e;
    font-weight: 500;
    font-size: 13px;
}
QPushButton.nav-btn:hover {
    background-color: #21262d;
    color: #f0f6fc;
}
QPushButton.nav-btn:checked {
    background-color: #238636;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1f242c, stop:1 #282e38);
    color: #ffffff;
    font-weight: 600;
    border-left: 3px solid #a371f7;
}

/* Cards and Panels */
QFrame.card {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 10px;
    padding: 16px;
}

QFrame.card-highlight {
    background-color: #1c2128;
    border: 1px solid #388bfd;
    border-radius: 10px;
    padding: 16px;
}

/* Buttons */
QPushButton {
    background-color: #21262d;
    border: 1px solid #30363d;
    border-radius: 6px;
    color: #c9d1d9;
    padding: 8px 16px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #30363d;
    border-color: #8b949e;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #161b22;
}
QPushButton:disabled {
    background-color: #161b22;
    border-color: #21262d;
    color: #484f58;
}

/* Primary Action Button (Generate) */
QPushButton.btn-primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8957e5, stop:1 #6e40c9);
    border: 1px solid #a371f7;
    color: #ffffff;
    font-weight: 600;
    font-size: 14px;
    padding: 10px 22px;
    border-radius: 8px;
}
QPushButton.btn-primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #9a67ea, stop:1 #7c4bd4);
    border-color: #b392f0;
}
QPushButton.btn-primary:pressed {
    background-color: #5a32a3;
}

/* Secondary Button */
QPushButton.btn-secondary {
    background-color: #21262d;
    border: 1px solid #30363d;
    color: #c9d1d9;
    padding: 8px 16px;
    border-radius: 6px;
}
QPushButton.btn-secondary:hover {
    background-color: #30363d;
    color: #ffffff;
}

/* Danger Button */
QPushButton.btn-danger {
    background-color: #21262d;
    border: 1px solid #da3633;
    color: #f85149;
    padding: 8px 16px;
    border-radius: 6px;
}
QPushButton.btn-danger:hover {
    background-color: #da3633;
    color: #ffffff;
}

/* Success Button */
QPushButton.btn-success {
    background-color: #238636;
    border: 1px solid #2ea043;
    color: #ffffff;
    font-weight: 600;
    padding: 8px 16px;
    border-radius: 6px;
}
QPushButton.btn-success:hover {
    background-color: #2ea043;
}

/* Inputs & Text Edits */
QTextEdit, QPlainTextEdit {
    background-color: #0d1117;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 12px;
    color: #f0f6fc;
    font-size: 14px;
    line-height: 1.5;
}
QTextEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #8957e5;
}

QLineEdit {
    background-color: #0d1117;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 8px 12px;
    color: #f0f6fc;
}
QLineEdit:focus {
    border: 1px solid #8957e5;
}

/* Comboboxes */
QComboBox {
    background-color: #21262d;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 6px 12px;
    color: #f0f6fc;
    min-height: 24px;
}
QComboBox:hover {
    border-color: #8b949e;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #161b22;
    border: 1px solid #30363d;
    selection-background-color: #30363d;
    selection-color: #ffffff;
    color: #f0f6fc;
    outline: none;
    padding: 4px;
}

/* Sliders */
QSlider::groove:horizontal {
    border: none;
    height: 6px;
    background: #21262d;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #8957e5;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #f0f6fc;
    border: 2px solid #8957e5;
    width: 14px;
    margin-top: -4px;
    margin-bottom: -4px;
    border-radius: 7px;
}
QSlider::handle:horizontal:hover {
    background: #ffffff;
    border-color: #a371f7;
}

/* Progress Bar */
QProgressBar {
    background-color: #21262d;
    border: 1px solid #30363d;
    border-radius: 6px;
    text-align: center;
    color: #ffffff;
    font-size: 11px;
    font-weight: 600;
    height: 14px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8957e5, stop:1 #2ea043);
    border-radius: 5px;
}

/* Tables */
QTableWidget, QTableView {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    gridline-color: #21262d;
    color: #f0f6fc;
}
QTableWidget::item, QTableView::item {
    padding: 10px;
    border-bottom: 1px solid #21262d;
}
QTableWidget::item:selected, QTableView::item:selected {
    background-color: #1f242c;
    color: #ffffff;
}
QHeaderView::section {
    background-color: #0d1117;
    border: none;
    border-bottom: 1px solid #30363d;
    color: #8b949e;
    padding: 8px 10px;
    font-weight: 600;
}

/* Labels */
QLabel.heading-1 {
    font-size: 24px;
    font-weight: 700;
    color: #f0f6fc;
}
QLabel.heading-2 {
    font-size: 18px;
    font-weight: 600;
    color: #f0f6fc;
}
QLabel.heading-3 {
    font-size: 15px;
    font-weight: 600;
    color: #f0f6fc;
}
QLabel.muted {
    color: #8b949e;
    font-size: 12px;
}
QLabel.badge {
    background-color: #21262d;
    border: 1px solid #30363d;
    border-radius: 4px;
    padding: 2px 8px;
    color: #8b949e;
    font-size: 11px;
}
QLabel.badge-success {
    background-color: #1f3b2b;
    border: 1px solid #238636;
    border-radius: 4px;
    padding: 2px 8px;
    color: #3fb950;
    font-size: 11px;
    font-weight: 600;
}

/* Scrollbars */
QScrollBar:vertical {
    border: none;
    background: #0d1117;
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #30363d;
    min-height: 24px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #8b949e;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
    background: none;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
QScrollBar:horizontal {
    border: none;
    background: #0d1117;
    height: 8px;
    margin: 0px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background: #30363d;
    min-width: 24px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover {
    background: #8b949e;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
    background: none;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
}
"""
