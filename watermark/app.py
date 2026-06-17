"""QApplication bootstrap."""

from __future__ import annotations

import sys


def main() -> int:
    from PyQt6.QtWidgets import QApplication

    from watermark.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Watermark")
    window = MainWindow()
    window.show()
    return app.exec()
