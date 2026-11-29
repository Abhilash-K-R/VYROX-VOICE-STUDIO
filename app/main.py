"""
Main application bootstrap and entrypoint for VYROX Voice Studio.
"""
import sys
import os

# Add root directory to sys.path so modules resolve cleanly
if getattr(sys, "frozen", False):
    ROOT_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from app.core.configuration import Configuration
from app.ui.main_window import MainWindow

def main():
    """Initializes and runs VYROX Voice Studio."""
    # High DPI Scaling attributes
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("VYROX Voice Studio")
    app.setOrganizationName("VYROX")
    app.setApplicationVersion("1.0.0")

    # Load configuration
    config = Configuration(root_dir=ROOT_DIR)

    # Initialize Main Window
    window = MainWindow(config)
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
