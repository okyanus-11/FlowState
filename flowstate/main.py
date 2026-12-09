"""FlowState desktop application entry point."""
from __future__ import annotations
import sys
from PySide6.QtWidgets import QApplication
from flowstate.core import AppConfig
from flowstate.ui import MainWindow, apply_theme


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FlowState")
    app.setOrganizationName("FlowState")
    apply_theme(app)
    window = MainWindow(AppConfig.load())
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
