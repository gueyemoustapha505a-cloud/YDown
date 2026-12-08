"""Entry point for YDown - 9:16 YouTube Video & Audio Downloader."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from ydown.config import APP_NAME, APP_VERSION
from ydown.ui.main_window import YDownWindow


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")

    window = YDownWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
