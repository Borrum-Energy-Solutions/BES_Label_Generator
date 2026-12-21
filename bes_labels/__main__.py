import argparse
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from .gui import MainWindow
from .storage import load_project


def main():
    parser = argparse.ArgumentParser(description="BES Label Generator")
    parser.add_argument("project", nargs="?", help="Optional project JSON file")
    options = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("BES Label Generator")
    window = MainWindow()
    if options.project:
        from pathlib import Path

        path = Path(options.project).resolve()
        try:
            window.set_project(load_project(path), path)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            QMessageBox.warning(window, "Open project", str(exc))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
