"""Oppstart: lager Qt-appen, åpner databasen og viser hovedvinduet."""

import os
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication

from flashkort import theme
from flashkort.main_window import MainWindow
from flashkort.storage import Storage


def default_db_path() -> Path:
    """Standardplassen for appdata. På Mac: ~/Library/Application Support/flashkort/."""
    folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return Path(folder) / "flashkort.db"


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("flashkort")  # må settes før default_db_path(), som bruker navnet
    theme.apply(app)  # før vinduene lages

    # FLASHKORT_DB lar deg peke på en annen databasefil, f.eks. for å prøve ting uten å røre de ekte kortene.
    storage = Storage(os.environ.get("FLASHKORT_DB") or default_db_path())
    window = MainWindow(storage)
    window.show()

    exit_code = app.exec()  # kjører til vinduet lukkes
    storage.close()
    sys.exit(exit_code)
